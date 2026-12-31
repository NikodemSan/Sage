/* Training step of Sage's own network, on a batch of real positions. BATCH=16384 cargo bench ... --bench sage */
mod common;
use bullet_trainer::{
    model::{InitSettings, ModelDefinition, ModelInputs, ModelWeights},
    optimiser::{Optimiser, adam::{AdamW, AdamWParams}},
    run::DefaultDevice,
};
const H: usize = 1024;
const Q: usize = 512;
const G: usize = 8;
const U: usize = 16;
const D: usize = 32;
fn main() {
    let batch: usize = std::env::var("BATCH").unwrap().parse().unwrap();
    let inputs = ModelInputs::default()
        .add_sparse("stm/pl", (6144, 1), 32)
        .add_sparse("ntm/pl", (6144, 1), 32)
        .add_sparse("stm/st", (14 * 768, 1), 32)
        .add_sparse("ntm/st", (14 * 768, 1), 32)
        .add_sparse("buckets", (G, 1), 1)
        .add_dense("base", (1, 1))
        .add_dense("targets", (1, 1));
    let defn = ModelDefinition::build(&inputs, |b, ((((((spl, npl), sst), nst), bk), base), target)| {
        let n = |s: f32| InitSettings::Normal { mean: 0.0, stdev: s };
        let shared = b.new_weights("shared", (H, 768), InitSettings::Zeroed);
        let a = b.new_weights("a", (H, 6144), n(0.03));
        let a = a + 0.25 * shared.repeat(8);
        let c = b.new_weights("c", (Q, 14 * 768), InitSettings::Zeroed);
        let bias = b.new_weights("b", (H, 1), InitSettings::Zeroed);
        let side = |pl, st| {
            let first = (a.slice_rows(0, Q).matmul(pl) + bias.slice_rows(0, Q)).crelu();
            let second = (a.slice_rows(Q, H).matmul(pl) + c.matmul(st) + bias.slice_rows(Q, H)).crelu();
            first * second
        };
        let x = side(spl, sst).concat(side(npl, nst));
        let direct = b.new_affine_custom("h/", H, G, 1);
        let p = b.new_affine_custom("p/", H, G * U, 1);
        let v = b.new_weights("v", (G, U), n(0.02));
        let d = b.new_affine_custom("d/", 2 * U, G * D, 1);
        let e = b.new_weights("e", (G, D), n(0.02));
        let z = p.forward(x).select(bk).crelu();
        let zz = z * z;
        let y = d.forward(z.concat(zz)).select(bk).crelu();
        let o = direct.forward(x).select(bk) + v.matmul(zz).select(bk) + e.matmul(y).select(bk);
        let out = base + o;
        let loss = out.sigmoid().squared_error(target);
        (Some(loss.reduce_sum_batch()), vec![("output".to_string(), out)])
    });
    let weights = ModelWeights::new(&defn, 151226);
    let device = DefaultDevice::new(0).unwrap();
    let mut opt = Optimiser::<_, AdamW<_>>::new(defn, weights, device, AdamWParams::default()).unwrap();
    let data = common::load_or_prepare_batch(&format!("work/sage-{batch}.batch"), || panic!("no batch"));
    // Loss before and after training on one fixed batch, with the weights saved for check.py.
    use bullet_compiler::tensor::TValue;
    let device = opt.device();
    let runner = bullet_trainer::run::StepRunner::new(&opt, batch, false).unwrap();
    let d = data.iter().map(|(n, v)| (n.clone(), bullet_gpu::buffer::Buffer::from_host(&device, v).unwrap())).collect();
    let slot = runner.slot(d).unwrap();
    let mut done = 0;
    for k in [0usize, 1, 10, 100, 300, 1000] {
        while done < k { runner.queue(&mut opt, &slot, 0.001).unwrap().finish().unwrap(); done += 1; }
        // Rate zero: reads the loss of the present weights without changing them.
        runner.queue(&mut opt, &slot, 0.0).unwrap().finish().unwrap();
        let TValue::F32(l) = runner.loss().to_host().unwrap() else { unreachable!() };
        println!("step {k} loss {:.9e}", l[0] / batch as f32);
        if k == 10 || k == 300 {
            for (n, v) in opt.cpu_weights().unwrap().iter() {
                let b: Vec<u8> = v.values.f32().iter().flat_map(|x| x.to_le_bytes()).collect();
                std::fs::write(format!("work/w{k}-{}.f32", n.replace('/', "_")), b).unwrap();
            }
        }
    }
}
