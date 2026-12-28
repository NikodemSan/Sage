import {gunzipSync} from "node:zlib"
import {readFileSync,writeFileSync} from "node:fs"
import {fileURLToPath} from "node:url"
import {resolve,dirname} from "node:path"
const base=resolve(dirname(fileURLToPath(import.meta.url)),'..')
const prior='portfolio-20261228/'
const reference='decision-replay-20261220/net4-product-decisions/'
const loadText=f=>readFileSync(resolve(base,f),'utf8').replaceAll('\r\n','\n')
const plain=f=>gunzipSync(readFileSync(resolve(base,f))).toString('utf8')
const table=s=>{let [h,...ls]=s.trim().split('\n').map(l=>l.split('\t'));return ls.map(l=>Object.fromEntries(h.map((k,i)=>[k,l[i]])))}
const matches=table(loadText(prior+'matches.tsv'))
const archives=table(loadText(prior+'games-objects.tsv')).map(o=>o.path.replace(/^research\/experiments\/codex\//,''))
const sets=table(loadText(prior+'logs.tsv')).map(item=>{
  const match=matches.find(m=>m.trial===item.trial)
  const paths=archives.filter(p=>p.startsWith(match.group+'/')&&/\/match\.pgn(\.gz)?$/.test(p))
       .map(p=>p.replace(/match\.pgn(\.gz)?$/,'match.jsonl.gz'))
  return {...item,...match,paths}
})
const contents=(_,i,file)=>plain(file)
check(sets.flatMap(m=>m.paths).length===132,'archive count')


// Codex, 2026-12-28. Historical analysis only. Wire input is the published JSONL.
function check(ok,hint){ if (!ok) throw Error(hint) }
const tag=(trial)=>trial==='product-fresh'||trial.endsWith('-long')?'long':'fast'
const us=(trial)=>trial==='product-fresh'||trial==='product'?'trial':'control'
function *games(batches,contents) {
  for (const {trial,paths,games,calls,W,D,L} of batches) {
    let n=0,m=0,results=[0,0,0]
    for (let i=0;i<paths.length;i++) {
      const file=paths[i], lines=contents(trial,i,file).trim().split('\n')
      let rows=[],seen={}
      for(const line of lines){
        let e=JSON.parse(line)
        if(e.event==='init') seen[e.engine]=e.ready.network
        if(e.event==='move'){
          let {response:r,request:q}=e
          check(!e.failure&&!r.fallback&&e.ply===(rows.length?rows[0].p+rows.length:e.ply),file)
          rows.push({fen:q.fen,p:e.ply,tm:e.before_ms,t:e.elapsed_ms,d:r.depth,s:r.score_cp,n:r.nodes,m:r.move,u:e.engine===us(trial),w:e.side==='white',id:e.pair})
        }
        if(e.event==='game'){
          check(rows.length===e.played&&rows[0].fen===e.fen&&rows.every(h=>h.id===e.pair&&h.w===((h.p&1)===0)),file)
          check(seen[us(trial)]==='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2',file+' incumbent')
          let score={'1-0':1,'0-1':-1,'1/2-1/2':0}[e.result]
          results[(e.white==='trial'?score:-score)+1]++
          n++;m+=rows.length
          yield {trial,key:trial+'#'+i+'#'+e.pair,clock:tag(trial),outcome:score*(e.white===us(trial)?1:-1),rows,end:e.termination}
          rows=[];seen={}
        }
      }
      check(!rows.length,file)
    }
    check(n===+games&&m===+calls&&results.join()===[L,D,W].join(),trial)
  }
}
function median(v){if(!v.length)return null
  let a=v.slice().sort((x,y)=>x-y),i=a.length>>1
  return (a[i]+a[(a.length-1)>>1])/2
}
const round=(x,d=3)=>Number.isFinite(x)?+x.toFixed(d):null
const summary=v=>[v.length,round(median(v)),round(v.reduce((a,b)=>a+b,0)/v.length)]
const square=(m)=>8*(8-(+m[1]))+m.charCodeAt(0)-97
function info(h,prev){
  const bb=h.fen.split(' ')[0].replaceAll('/','').replace(/[1-8]/g,x=>'.'.repeat(+x))
  const n=64-(bb.match(/\./g)||[]).length, from=square(h.m),to=square(h.m.slice(2)),pc=bb[from].toLowerCase()
  const capture=bb[to]!=='.'||(pc==='p'&&to%8!==from%8)
  const kind=h.m.length>4?'promotion':capture?(prev?.m.slice(2,4)===h.m.slice(2,4)?'retake':'take'):(pc==='p'?'pawn':pc==='k'?'king':'piece')
  const qs=bb.includes('q')&&bb.includes('Q')
  const band=n>28?'29-32':n>20?'21-28':n>12?'13-20':n>4?'5-12':'2-4'
  const mat=[...bb].reduce((s,c)=>s+({p:-1,n:-3,b:-3,r:-5,q:-9,P:1,N:3,B:3,R:5,Q:9}[c]||0),0)*(h.w?1:-1)
  return {n,band,pc,kind,qs,mat}
}
function budget(h,clock){
  const t=Math.max(Math.floor(h.tm)-150,50),inc=clock==='long'?500:100
  let soft=Math.min(t/Math.max(14,32-Math.floor(h.p/4))+.9*inc,.25*t)
  let hard=Math.min(.4*t,4*soft)
  if(t<3000){soft=Math.min(.08*t,soft);hard=Math.min(.2*t,hard)}
  return [Math.max(soft,5),Math.max(hard,10)]
}
const scored=h=>!!h&&Number.isFinite(h.s)&&h.n>0

// Both players' views, the two sides of each decisive game, and clock exposure.
function run(it) {
  let views=[],pairs=new Map(),same={},detail=[]
  function add(obj,key,values){
    const row=(obj[key]??={})
    for(const [k,v] of Object.entries(values))row[k]=(row[k]||0)+v
  }
  function divide(obj){return Object.fromEntries(Object.keys(obj).sort().map(key=>[key,obj[key].map(summary)]))}
  function collect(obj,key,values){
    let a=(obj[key]??=values.map(()=>[]));values.forEach((v,i)=>{if(Number.isFinite(v))a[i].push(v)})
  }
  const clockRead={},timing={},timing2={},gates={},stamps={},compare={},turns={}
  let n=0,calls=0,n13=0
  for(const g of it) {
    const {rows,trial,outcome,clock,key,end}=g
    n++;calls+=rows.length
    const id=trial+'|'+rows[0].fen
    if(pairs.has(id)){
      const a=pairs.get(id)
      pairs.delete(id)
      let k=0
      while(k<Math.min(a.rows.length,rows.length)&&a.rows[k].m===rows[k].m)k++
      const f=rows[k],b=a.rows[k]
      let val=outcome+a.outcome
      const axis=k===0?'initial':k<=2?'1-2':k<=6?'3-6':k<=14?'7-14':f&&b?'15+':'same'
      const ev={pairs:1,endDiff:+(val!==0),swing:val}
      add(same,trial+'|'+axis,ev);add(same,clock+'|'+axis,ev)
      if(f&&b) {
        check(f.fen===b.fen&&b.u!==f.u,trial)
        let [u,v]=f.u?[f,b]:[b,f]
        if(scored(u)&&scored(v)) {
          const both=info(u),other=info(v)
          let diff=u.s-v.s
          const who=diff>15?'T13+':diff< -15?'T13-':'similar'
          const isCap=x=>['take','retake'].includes(x.kind)
          const shape=isCap(both)===isCap(other)?(isCap(both)?'both capture':'both quiet'):(isCap(both)?'only T13 capture':'only opponent capture')
          const rest={...ev,T13wins:+(val>0),T13losses:+(val<0),T13mean:u.s,oppmean:v.s}
          for(const label of [who,shape]){add(compare,trial+'|'+label,rest);add(compare,clock+'|'+label,rest)}
        }
      }
    } else pairs.set(id,g)
    for (const own of [true,false]){
      const arm=own?'T13':'other',sign=outcome*(own?1:-1)
      const idx=rows.map((h,i)=>h.u===own&&scored(h)?i:-1).filter(i=>i>=0)
      if(own)n13+=idx.length
      const side=idx.map(i=>rows[i])
      const cross=(target,multi)=>{
        let i=idx.length
        while(i>0&&side[i-1].s*multi>=target)i--
        return i<idx.length?i:null
      }
      const result=['loss','draw','win'][sign+1]
      const total=side.reduce((s,h)=>s+h.t,0)
      let sec=rows.filter(h=>h.u===own).at(-1).tm/1000
      let close=side.findLastIndex(h=>Math.abs(h.s)<100)
      let mid=side.findLastIndex(h=>info(h).n>=13&&Math.abs(h.s)<100)
      let high=side.findLastIndex(h=>info(h).n>=21&&Math.abs(h.s)<100)
      const vector=[sec,close>=0?side[close].tm/1000:null,mid>=0?side[mid].tm/1000:null,high>=0?side[high].tm/1000:null,total/1000,Math.min(...side.map(h=>h.tm))/1000]
      for(const src of [clock,trial])collect(clockRead,[src,arm,result].join('|'),vector)
      const red=new Set(),orange=new Set()
      if(sign!==0){
        for(const target of [50,100,150]){
          const j=cross(target,sign)
          const h=side[j],a=side[j-1],r=idx[j]
          const oi=rows.map((x,i)=>x.u!==own&&scored(x)?i:-1).filter(i=>i>=0)
          let v=oi.length
          while(v>0&&-sign*rows[oi[v-1]].s>=target)v--
          let opp=oi[v],lead=opp-r
          const firstIndex=Number.isFinite(lead)?Math.min(opp,r):r
          const prior=side.findLast(x=>x.p<rows[firstIndex]?.p)
          const kind=h?info(h,rows[r-1]):null
          const [soft,hard]=a?budget(a,clock):[0,0]
          const when=a&&rows[idx[j-1]+1]
          const before=a&&rows[idx[j-1]-1]
          const key1=[clock,arm,result,target].join('|')
          const sample=[h?.p,h?.tm/1000,lead,prior?.s,prior?.t/1000,a?.s,a?.t/1000,a?.t/soft,scored(when)?-when.s:null,scored(before)?-before.s:null]
          collect(stamps,key1,sample)
          const cat=j===null||opp===undefined?'missing':lead<=-5?'opp by 5+':lead===-3?'opp by 3':lead===-1?'opp by 1':lead===1?'self by 1':lead===3?'self by 3':'self by 5+'
          for(const src of [trial,clock])add(turns,[src,arm,result,target].join('|'),{[cat]:1,first:+(j===0)})
          if(clock==='long'&&own)views.push([trial,rows[0].fen,sign,target,canon(h),canon(a),canon(when),canon(before),canon(rows[opp]),lead,kind?.n])
          if(target===100&&sign<0&&j!==null){
            for(let k=Math.max(0,j-8);k<j;k++)orange.add(idx[k])
            if(j>0)red.add(idx[j-1])
          }
        }
      }
      for(let j=0;j<side.length;j++){
        const i=idx[j],h=side[j],b=rows[i-1],e=rows[i+1],f=rows[i+2]
        let [soft,hard]=budget(h,clock)
        let ratio=h.t/soft
        let band=ratio<.45?'a <.45':ratio<.7?'b .45-.7':ratio<1?'c .7-1':ratio<1.6?'d 1-1.6':h.t<.98*hard?'e 1.6+':'f hard'
        let rate=clock==='long'?h.tm/120000:h.tm/10000
        const base=(h.s>=-99&&h.s<=99&&scored(f))
        let ev={calls:1,ms:Math.round(h.t),red:+red.has(i),orange:+orange.has(i),close:+base,
          jump:+(base&&h.s-f.s>=50),jumpPlus:+(base&&f.s-h.s>=50),jumpLose:+(base&&h.s-f.s>=50&&sign<0)}
        for(const src of [trial,clock])add(timing,[src,arm,band].join('|'),ev)
        if(!base)continue
        const {n,qs,mat,kind,band:phase}=info(h,b)
        const behind=scored(b)?-b.s-h.s:null
        const shift=scored(e)?-e.s-h.s:null
        const extra={...ev,seen:+(behind!==null&&behind<=-25),seen50:+(behind!==null&&behind<=-50),surprise:+(shift!==null&&shift<=-25),surprise50:+(shift!==null&&shift<=-50),noReply:+!scored(e),alreadyLost:+(h.s<=-50),ahead:+(h.s>=50),lose:+(sign<0),win:+(sign>0)}
        const labels=[phase,kind,qs?'queens':'no-queens',mat===0?'equal mat':mat>0?'mat up':'mat down',h.s<=-50?'behind':h.s>=50?'ahead':'central',
          'd'+(h.d<(clock==='long'?18:13)?'low':h.d<(clock==='long'?22:17)?'mid':'high'),
          'time'+Math.min(4,Math.floor(rate*5)),band,'all',behind===null?'prev none':behind<=-25?'prev lower':behind>=25?'prev higher':'prev near']
        const k1=h.s-f.s>=50?'drop':'rest'
        for(const l of labels){
          add(timing2,clock+'|'+arm+'|'+l,extra)
          add(gates,clock+'|'+arm+'|'+l+'|'+k1,extra)
        }
        if(clock==='long'&&own&&red.has(i))detail.push([trial,key,h.p,h.m,h.s,h.tm,h.t,h.d,n,kind,mat,behind,shift,f.s])
      }
    }
  }
  check(!pairs.size,'pairs')
  return {n,calls,n13,clockRead:divide(clockRead),stamps:divide(stamps),turns,timing,timing2,gates,views,detail,same,compare}
}
function canon(h){return h?[h.p,h.m,h.s,round(h.tm/1000),round(h.t/1000),h.d]:null}

// Index the forecasts available before selecting a move. Keep all adjacent calls, including nulls.
function shock(lit) {
  let obj={},exposures={}
  for (const {trial,clock,rows,outcome} of lit)for(let i=2;i+2<rows.length;i++){
    const [b,v,h,r,x]=rows.slice(i-2,i+3)
    if(!scored(b)||!scored(h)||!scored(x)||Math.abs(h.s)>=100||Math.abs(b.s)>=200)continue
    const a=rows[i+4],z=rows[i+6],y=h.u?outcome:-outcome
    const jump=x.s<=h.s-50,valid=scored(a)&&scored(z)
    const trough=valid?Math.max(x.s,a.s,z.s):null
    const old=Math.min(b.s,h.s),min=valid&&trough<=old-25
    const any=valid&&trough<=h.s-25
    const live=jump&&any
    const far=jump&&min
    const reversal=live&&z.s<=b.s-25
    const deep=h.d>=25
    const level=h.s===0&&b.s===0
    const swing=h.s-b.s
    const visible=scored(v)&&scored(r)
    const predicted=visible&&h.s+v.s>=25
    const opp=visible&&v.s+b.s>=25
    const after=visible&&h.s+r.s>=25
    const swingOther=visible&&r.s-v.s>=25
    const sel=swing>=25?'rise':swing<=-25?'fall':level?'zero':'middle'
    const both=visible&&v.s+b.s<=10&&v.s+h.s>=25
    const label=sel==='rise'?(b.s<=-25?'rise-escape':b.s<25?'rise-flat':'rise-grow'):null
    const q={moves:1,time:Math.round(h.t),jump:+jump,valid:+valid,persist:+live,over:+far,anyOver:+min,finalOver:+reversal,
      loses:+(y<0),losePersist:+(live&&y<0),loseOver:+(far&&y<0),wins:+(y>0),winPersist:+(live&&y>0),bothScored:+visible,oppLow:+predicted,
      priorLow:+opp,afterLow:+after,oppBetter:+swingOther,consistent:+both,overSeen:+(far&&predicted),persistentSeen:+(live&&predicted)}
    for (const pref of [clock,trial,clock+'|'+(h.u?'T13':'other')]) {
      for(const lab of ['all',sel,label]){
        if(!lab)continue
        const row=(obj[pref+'|'+lab]??={})
        for(const [k,v] of Object.entries(q))row[k]=(row[k]||0)+v
      }
    }
    const band=Math.floor((h.s+100)/25),piece=info(h).band,group=(h.d<(clock==='long'?22:16)?'lower':'higher')
    const cell=(exposures[clock+'|'+trial+'|'+(h.u?'T':'O')+'|'+band+'|'+piece+'|'+group]??=Array(8).fill(0))
    let off=sel==='rise'?4:0
    cell[off]++;cell[off+1]+=+live;cell[off+2]+=+far;cell[off+3]+=+min
  }
  let match={}
  for(const [k,v] of Object.entries(exposures)){
    if(!v[0]||!v[4])continue
    const row=(match[k.split('|')[0]]??=Array(8).fill(0))
    for(let i=0;i<8;i++)row[i]+=v[i]*(i>=4?1:v[4]/v[0])
  }
  return {obj,match}
}

// A separate 360 games with independent engine scores and targeted historical replays.
function labels(s,b,d,n,m) {
  const close=Math.abs(s)<100&&b!==null&&Math.abs(b)<200
  const eff=d-1.6*Math.log2(n/1500000)
  return ['all',close?'included':'outside',close?(s-b>=25?'rise':s-b<=-25?'fall':s===0&&b===0?'zero':'middle'):null,
    m>=21?'crowded':m>=13?'medium':'sparse',d<22?'low':d<26?'mid':'deep',
    eff<22?'effLow':eff<26?'effMid':'effHigh',Math.abs(s)<25?'equal':Math.abs(s)<100?'edge':'large',
    Math.abs(s)>=25&&Math.abs(s)<100&&d<25?'active':null,
    b!==null&&Math.abs(s-b)>=15&&Math.abs(s)<=130?'swing':null,
    Math.abs(s)<=130&&(d<22||(b!==null&&Math.abs(s-b)>=15))?'alert':null].filter(Boolean)
}
function teacher(decisions, replays) {
  let index=new Map(),reports={},seen=new Set(),replayed=new Map(replays.map(r=>[r.round+'|'+r.ply,r])),saves=[]
  for(let row of decisions)index.set(row.round+'|'+row.decision.ply,row)
  for(let row of decisions){
    const h=row.decision,{depth:d,score_cp:s,pc:m,nodes:n}=h
    const key=row.round+'|'+h.ply
    const b=index.get(row.round+'|'+(h.ply-2))?.decision?.score_cp??null
    const first=row.primary&&!seen.has(row.round)
    if(first)seen.add(row.round)
    const r=replayed.get(key)
    const verified=r?.status==='verified'&&r.role==='event'
    const recovered=verified&&r.recovered==='True'
    const risk=labels(s,b,d,n,m)
    const tm=h.before_ms
    const [soft,hard]=budget({tm,p:h.ply},'long')
    const cost=h.elapsed_ms
    if(b!==null&&tm>=20000&&Math.abs(s)<=130&&Math.abs(b)<=200&&cost<Math.min(.08*tm,.5*hard))for(const t of [15,20,25])if(Math.abs(s-b)>=t){
      risk.push('selected'+t)
      risk.push('selected'+t+(s>b?'up':'down'))
    }
    if(recovered)saves.push([row.round,h.ply,s,b,d,n,m,round(h.elapsed_ms),round(h.before_ms),+r.change_expected])
    for(const k of risk){
      let z=(reports[k]??=Array(13).fill(0))
      const add=[1,Math.round(h.elapsed_ms),+!row.agreement,+row.flag,+row.primary,+first,+(row.primary&&row.score!==1),+verified,+recovered,
       row.first?.delta2k??0,row.primary?row.second.delta2k:0,+(r?.status==='verified'&&r.role==='control'),+(r?.status==='verified'&&r.role==='control'&&r.chosen!==r.played)]
      add.forEach((v,i)=>z[i]+=v)
    }
  }
  check(reports.all[0]===20648&&reports.all[4]===100&&reports.all[5]===65&&reports.all[8]===13,'teacher')
  return {reports,saves}
}

function read(games0) {
  let out=[]
  for(const g of games0){
    for(const own of [true,false]){
      const raw=g.rows.filter(h=>h.u===own),rows=raw.filter(scored)
      const y=own?g.outcome:-g.outcome
      function slide(f) {
        let i=rows.length
        while(i>0&&f(rows[i-1].s))i--
        return i<rows.length?i:null
      }
      const past=rows.map(h=>h.s)
      const event=y?slide(s=>y*s>=50):slide(s=>s<25)
      const eligible=y!==0||event>0&&Math.max(...past.slice(Math.max(0,event-5),event))>=50
      const near=eligible&&event>0?event:null
      const later=y!==0?slide(s=>y*s>=100):null
      let a=[]
      for(let j=0;j<rows.length;j++){
        const h=rows[j],b=rows[j-1],e=rows[j+1]
        const old=b&&b.p===h.p-2?b.s:null
        const loss=!!(e&&e.p===h.p+2&&Math.abs(h.s)<100&&e.s<=h.s-50)
        const sustained=loss&&j+3<rows.length&&rows.slice(j+1,j+4).every(r=>r.s<=h.s-25)
        const n=info(h).n,[soft,hard]=budget(h,g.clock)
        const danger=near!==null&&near-j<=4&&j<near
        const crisis=later!==null&&later-j<=4&&j<later
        const ratio=h.t/soft
        a.push([h.p,h.s,h.d,h.n,n,old,Math.round(h.tm),Math.round(h.t),round(ratio,4),+danger,+crisis,+loss,+sustained])
      }
      out.push([g.trial,own,y,g.key,near!==null,later!==null,a])
    }
  }
  return out
}

function profile(xs) {
  let out={}
  for(const [trial,own,y,id,hasEvent,hasLater,rows] of xs)for(const v of rows){
    let [p,s,d,n,m,b,t,e,r,event,later,loss,sustained]=v
    const adj=d-1.6*Math.log2(n/1500000)
    const key=(a)=>{const row=(out[a]??=Array(13).fill(0))
      const add=[1,e,event*e,later*e,y<0?event:0,y>0?event:0,y===0?event:0,y<0?later:0,y>0?later:0,loss,sustained,+(Math.abs(s)<100),r]
      add.forEach((v,i)=>row[i]+=v)}
    key('all');key('s '+(s<-150?'-151':s<=-100?'-150':s<=-50?'-99':s<=-25?'-49':s<=-10?'-24':s<0?'-9':s===0?'0':s<10?'1':s<25?'10':s<50?'25':s<100?'50':s<=150?'100':'151'))
    key('pieces '+(m>28?'29+':m>20?'21-28':m>=13?'13-20':m>8?'9-12':'<9'))
    key('effective '+Math.floor(Math.min(28,Math.max(18,adj))/2)*2)
    key('depth '+Math.floor(Math.min(28,Math.max(18,d))/2)*2)
    if(b!==null)key('delta '+(b-s>=25?'drop25':b-s>=10?'drop10':b-s>0?'drop':b-s===0?'even':b-s>-10?'gain':b-s>-25?'gain10':'gain25'))
    key('spend '+(r<.4?'a':r<.55?'b':r<.7?'c':r<1?'d':'e'))
    key('ply '+Math.floor(Math.min(140,p)/20)*20)
  }
  return out
}

// The original line and scores are fixed, including after a change of time.
// A proportional clock rescaling is an approximation, independent of any scoring.
function simulate(xs,threshold=20,mult=2.5,mode="both") {
  let obj={},fin={},byGroup={}
  for(const [trial,own,y,id,hasEvent,hasLater,rows] of xs){
    let delta=0,lo=120000,total=0,extra=0,trig=0,windows=0,late=0
    function count(group,add){
      const o=(obj[group]??=Array(add.length).fill(0))
      add.forEach((v,i)=>o[i]+=v)
    }
    for(const [p,s,d,n,m,b,t,e,r,event,later,loss,sustained] of rows){
      const tm=t-delta
      const old=budget({tm:t,p},'long')
      const [soft,hard]=budget({tm,p},'long')
      let cost=e*soft/old[0]
      const eligible=b!==null&&tm>=20000&&Math.abs(s)<=130&&Math.abs(b)<=200&&(mode==='down'?b-s:Math.abs(s-b))>=threshold
      const paid=eligible&&cost<Math.min(.08*tm,.5*hard)
      const aim=paid?Math.min(mult*cost,.15*tm,.9*hard):cost
      extra+=aim-cost;trig+=+paid;total+=e
      delta+=aim-e;lo=Math.min(lo,tm-aim+500)
      windows+=paid&&event;late+=paid&&later
      const add=[1,e,aim,+paid,+event,event*e,event*aim,+later,later*e,later*aim,loss,loss*e,loss*aim]
      for(const lab of ['all',trial,own?'T13':'other',paid?'boost':'rest',hasEvent?'event game':'rest game',p<40?'start':p<80?'middle':'late',
            (m>=21?'21+':m>=13?'13-20':'2-12'),(s>=-130&&s<=130?'close':'far'),['loss','draw','win'][y+1],m>=13&&Math.abs(s)<=130?'close 13+':'remaining'])count(lab,add)
    }
    const last=rows.at(-1),end=last[6]-last[7]+500-delta
    for(const lab of ['all',trial,own?'T13':'other',['loss','draw','win'][y+1]]) {
      const sets=(fin[lab]??=Array.from({length:9},()=>[]))
      ;[trig,total,extra,delta,lo,end,windows,late,+(lo<3000)].forEach((v,i)=>sets[i].push(v))
    }
  }
  for(const [k,v] of Object.entries(fin))byGroup[k]=v.map(s=>[...summary(s),round(Math.min(...s)),round(Math.max(...s))])
  return {cost:Object.fromEntries(Object.entries(obj).map(([k,v])=>[k,v.map(x=>Math.round(x))])),end:byGroup}
}
function summarize(hist,sh,tests,profile1,sim) {
  const members=(v,ks)=>Object.fromEntries(ks.map(k=>[k,v[k]]))
  const few=(v,fn)=>Object.fromEntries(Object.entries(v).filter(([k,_])=>fn(k)))
  return {
    calls:[hist.n,hist.calls,hist.n13],
    clock:members(hist.clockRead,['long|T13|loss','long|T13|win','long|T13|draw']),
    crossings:few(hist.turns,k=>k.includes('|loss|100')&&!k.startsWith('fast|')&&/^(long|dense-long|packed-long|product-fresh)\|/.test(k)),
    divergence:few(hist.same,k=>/^long\|/.test(k)||k.endsWith('|initial')),
    shocks:few(sh.obj,k=>/^(long|fast|dense-long|product-fresh|packed-long)\|(all|rise|fall|zero|middle)$/.test(k)),
    matched:sh.match,teacher:tests,
    table:few(profile1,k=>k.startsWith('depth ')||k.startsWith('delta ')||k==='all'),
    simulation:sim.map(({mode,threshold,mult,output})=>({mode,threshold,mult,total:output.cost.all,boost:output.cost.boost,base:output.cost.rest,runs:output.end.all}))
  }
}
function scenarios(xs){
  return ['both','down'].flatMap(mode=>[15,20,25].map(threshold=>{
    const mult=mode==='down'?3:2.5
    return {mode,threshold,mult,output:simulate(xs,threshold,mult,mode)}
  }))
}

const hist=run(games(sets,contents))
check(hist.n===7680&&hist.calls===1062922&&hist.n13===508368,'coverage')
const sh=shock(games(sets,contents))
const tests=teacher(JSON.parse(plain(reference+'decisions.json.gz')),table(loadText(reference+'replays.tsv')))
const xs=read(games(sets.filter(item=>item.clock==='120+0.5'),contents))
const profile1=profile(xs),sim=scenarios(xs)
const report=summarize(hist,sh,tests,profile1,sim)
const saved=JSON.parse(loadText('product-clock-review-20261228/results.json'))
check(JSON.stringify(saved)===JSON.stringify(report),'readout')
if(process.argv[2]) writeFileSync(process.argv[2],JSON.stringify({hist,sh,tests,profile1,sim},null,2)+'\n',{flag:'wx'})
console.log('Reproduced',report.calls)
