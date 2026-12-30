// Codex, 30 December 2026. Run node select.mjs from this folder alongside both original game archives.
import {readFileSync,writeFileSync,existsSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const pins=JSON.parse(readFileSync('sources.json')).files
function archiveLater(){
  return archive(path=>{
    const zip=path.endsWith('.gz')
    const data=readFileSync('../'+path)
    const b=data
    const blob=createHash('sha1').update('blob '+b.length+'\x00').update(b).digest('hex')
    assert.equal(blob,pins[path],path)
    return (zip?gunzipSync(b):b).toString('utf8')
  })
}
function emit(name,x){
  if(existsSync(name))assert.deepEqual(JSON.parse(readFileSync(name)),x)
  else writeFileSync(name,JSON.stringify(x)+'\n',{flag:'wx'})
}
const weight="b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2"
const check=(v,msg)=>{ if(!v) throw Error(msg) }
const pieceCount=fen=>(fen.split(' ')[0].match(/[prnbqk]/ig)||[]).length
const boardKey=fen=>fen.split(' ').slice(0,4).join(' ')
const valid=x=>x&&x.d>0&&x.n>0&&Number.isFinite(x.s)
const up=(x,k)=>Math.round(x*10**k)/10**k
const sum=(a,key=x=>x)=>a.reduce((s,e)=>s+key(e),0)
const med=a=>{let v=a.filter(Number.isFinite).sort((x,y)=>x-y);return v.length?(v[(v.length-1)>>1]+v[v.length>>1])/2:null}
const arms=['control','trial']
function archive(load) {
  let games=[],baseFiles,seen=new Set()
  for(const set of ['runtime','policy']){
    const directory='product-'+set+'-games-20261229/'
    const ours=set==='runtime'?'trial':'control'
    const get=n=>JSON.parse(load(directory+n))
    const plan=get('match/evidence/plan.json')
    const scores=get('match-scores.json')
    const result=get('match-result.json')
    const audit=get('opening-audit.json')
    const grades=new Map(audit.audit.filter(x=>x.selected).map(x=>[x.fen,x.cp]))
    check(grades.size===180&&Object.values(plan.weights).every(x=>x===weight),set)
    const identity=JSON.stringify(plan.files[ours])
    check(!baseFiles||identity===baseFiles,'incumbent files')
    baseFiles=identity
    check(plan.games_planned===360&&plan.timing.initial_ms===120000&&plan.timing.increment_ms===500,'clock')
    let rounds=Array(360).fill(null)
    for(const cpu of plan.lanes){
      const schedule=plan.schedule[cpu]
      const src=directory+'match/evidence/cpu'+cpu+'/match.jsonl.gz'
      const rows=load(src).trimEnd().split('\n').map(JSON.parse)
      const setup=rows.shift()
      check(setup.cpu===cpu&&setup.plan_sha256===scores.frozen.plans[0],src)
      let cur=0
      for(const expected of schedule){
        const {round,fen,white,black}=expected, played=scores.rounds[round-1]
        check(played.round===round&&played.cpu===cpu&&played.fen===fen&&played.white===(white==='trial'),src)
        check(grades.has(fen)&&rounds[round-1]===null,src)
        for(const arm of [white,black]){
          const init=rows[cur++]
          check(init.event==='init'&&init.accepted&&init.pair===round&&init.engine===arm&&init.ready.network===weight,src)
        }
        let turns=[],clocks={control:120000,trial:120000}
        for(let i=0;i<played.plies;i++){
          const e=rows[cur++], r=e.response, u=e.request, arm=i%2?black:white
          check(e.event==='move'&&!e.failure&&!r.fallback&&e.engine===arm&&e.pair===round&&e.ply===16+i,src)
          check(e.before_ms===clocks[arm]&&u.time_left_ms===Math.floor(clocks[arm])&&e.elapsed_ms<=e.before_ms,src)
          clocks[arm]=e.before_ms-e.elapsed_ms+500
          check(i||u.fen===fen,'fen')
          turns.push({a:arm===ours?'compact':set==='runtime'?'prior':'policy',p:e.ply,fen:u.fen,n:r.nodes,s:r.score_cp,d:r.depth,t:e.elapsed_ms,tm:e.before_ms,m:r.move,c:pieceCount(u.fen)})
        }
        const e=rows[cur++]
        check(e.event==='game'&&e.pair===round&&e.played===turns.length&&e.sage_score===played.score&&e.termination===played.termination,src)
        const win=({'1-0':1,'0-1':-1,'1/2-1/2':0})[e.result]
        check((white==='trial'?win:-win)===2*played.score-1,src)
        rounds[round-1]={set,round,fen,cp:grades.get(fen),win,why:e.termination,turns}
      }
      check(cur===rows.length,src)
    }
    check(rounds.every(Boolean)&&sum(scores.rounds,x=>x.score)===result.points,'score')
    for(let i=0;i<360;i+=2){
      const f=rounds[i],s=rounds[i+1]
      const k=boardKey(f.fen)
      check(!seen.has(k)&&f.fen===s.fen&&f.turns[0].a!==s.turns[0].a,'pair')
      seen.add(k)
    }
    games.push(...rounds)
  }
  check(seen.size===360&&games.length===720,'archive')
  return games
}

const games=archiveLater()
function limits(h,clock=h.tm) {
  const t=Math.max(Math.floor(clock)-150,50)
  let soft=Math.min(t/Math.max(14,32-Math.floor(h.p/4))+.9*500,.25*t)
  let hard=Math.min(.4*t,4*soft)
  if(t<3000){soft=Math.min(.08*t,soft);hard=Math.min(.2*t,hard)}
  return [Math.max(soft,5),Math.max(hard,10)]
}
function turns(games){
  const rows=[]
  for(const g of games){
    for(let i=0;i<g.turns.length;i++){
      const h=g.turns[i]
      const own=d=>{const x=g.turns[i+2*d];return valid(x)?x.s:null}
      const rival=d=>{const x=g.turns[i+1+2*d];return valid(x)?-x.s:null}
      if(!valid(h))continue
      const prev=own(-1), prior=own(-2)
      const [soft,hard]=limits(h)
      const change=prev==null?null:h.s-prev
      const gate=change!=null&&Math.abs(h.s)<=130&&Math.abs(prev)<=200&&h.tm>=20000&&h.t<Math.min(h.tm*.08,hard*.5)
      const drop=gate&&change<=-20
      const o=rival(-1),r=rival(0)
      const next=own(1),x2=own(2),x3=own(3)
      const ahead=prev>=25&&prev<=130&&prior>=25&&prior<=130
      const middle=h.c>=13&&h.c<=28
      const lead=ahead&&middle&&Math.abs(h.s)<=130&&h.tm>=20000
      const quiet=h.s===0&&prev===0
      const white=i%2===0
      rows.push({...h,prev,prior,o,r,next,x2,x3,soft,hard,change,drop,gate,ahead,middle,lead,quiet,white,
                 g,i,key:g.set+'/'+g.round+'/'+h.a,grade:g.cp*(white?1:-1),outcome:g.win*(white?1:-1)})
    }
  }
  return rows
}
const once=rows=>{const used=new Set();return rows.filter(x=>!used.has(x.key)&&used.add(x.key))}
const subset=(rows,p)=>rows.filter(p).length
const wdl=rows=>[1,0,-1].map(k=>subset(rows,x=>x.outcome===k))
const small=(n,ds=1)=>n==null?null:up(n,ds)
const time=rows=>small(sum(rows,x=>x.t)/1000)
const between=(v,l,h)=>v!=null&&v>=l&&v<=h
const low=(v,limit=10)=>v!=null&&v<=limit
const pairfade=x=>[x.next,x.x2].every(s=>low(s))
const lasts=x=>[x.next,x.x2].every(s=>s>=25)
function fade(x,n=6){
  const t=x.g.turns
  for(let j=0;j<n;j++){
    const u=t[x.i+j*2],v=t[x.i+j*2+2]
    if(valid(u)&&valid(v)&&u.s<=10&&v.s<=10)return j
  }
  return null
}
const data=turns(games)
const active=data.filter(x=>x.a==='compact')

const byKey=new Map(data.map(x=>[x.key+'/'+x.p,x]))
const back=(x,k)=>byKey.get(x.key+'/'+(x.p-2*k))
const givesRepeat=(x,k=1)=>{
 let h=x.g.turns[x.i+k]
 return !!h&&x.g.turns.slice(0,x.i+k).some(y=>boardKey(y.fen)===boardKey(h.fen))
}
const trigger=t=>t.lead&&low(t.s)&&low(t.next)
const fall=once(active.filter(trigger))

// Retrospective matching by information available before a move. Future scores only define groups.
const gameId=x=>x.g.set+'/'+x.g.round
const pairId=x=>x.g.set+'/'+Math.ceil(x.g.round/2)
const pairByGame=g=>g.set+'/'+Math.ceil(g.round/2)
function subsets(){
  let state=30122621
  const choose=n=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return Math.floor((state/4294967296)*n)}
  const pairs=new Set()
  for(const set of ['runtime','policy']){
    const todo=Array.from({length:180},(_,i)=>i+1)
    for(let j=0;j<45;j++)pairs.add(set+'/'+todo.splice(choose(todo.length),1)[0])
  }
  return pairs
}
const inSample=subsets()
const sample=active.filter(x=>inSample.has(pairId(x)))
const people=new Set(fall.map(pairId))
const controls=active.filter(x=>x.lead&&x.s>=25&&x.next>=25&&!people.has(pairId(x)))
const used=new Set()
const cost=(x,y)=>Math.abs(x.prev-y.prev)/15+Math.abs(x.prior-y.prior)/20+Math.abs(x.c-y.c)/3+
  Math.abs(x.tm-y.tm)/20000+Math.abs(x.p-y.p)/20+Math.abs(x.grade-y.grade)/20+(x.white===y.white?0:.5)
const fits=[]
for(const x of fall){
  let best=Infinity,match
  for(const y of controls)if(x.g.set===y.g.set&&!used.has(pairId(y))){
    const c=cost(x,y)
    if(c<best){best=c;match=y}
  }
  check(!!match,'coverage')
  fits.push([x,match,best])
  used.add(pairId(match))
}
const held=fits.map(([x,y])=>y)
const prior=xs=>xs.map(x=>back(x,1))
function allocation(rows){
  const debt=new Map()
  const funds=new Map()
  let spent=0,transfer=0,base=0,gross=0,credit=0,paid=0,mins=120000
  for(const x of rows){
    const tm=x.tm-(debt.get(x.key)||0)
    const [soft,hard]=limits(x,tm)
    const nominal=x.t*soft/x.soft
    const boost=x.change!=null&&x.change<=-20&&Math.abs(x.s)<=130&&Math.abs(x.prev)<=200&&tm>=20000&&nominal<Math.min(.08*tm,.5*hard)
    const price=boost?Math.min(3*nominal,.15*tm,.9*hard):nominal
    if(boost){paid++;base+=x.t;gross+=price}
    else{spent+=x.t;transfer+=price}
    mins=Math.min(mins,tm-price)
    credit+=price-nominal
    debt.set(x.key,x.tm-tm+price-x.t)
    funds.set(x,{boost,price,tm,soft,hard})
  }
  return {funds,result:{games:debt.size,paid,base:small(base/1000),gross:small(gross/1000),spent:small(spent/1000),transfer:small(transfer/1000),
     extra:small(credit/1000),otherReductionPct:small(100-100*transfer/spent,2),medianDebtSec:small(med([...debt.values()])/1000,2),
     minPostMoveMs:small(mins)}}
}
const {funds,result}=allocation(active)
const charged=sample.filter(x=>funds.get(x).boost)
const sampleDrops=sample.filter(x=>x.drop)
const desired=new Map()
const request=(x,tag)=>{
  if(!desired.has(x))desired.set(x,[])
  desired.get(x).push(tag)
}
for(const [index,[x,y]] of fits.entries()){
  for(const [role,t] of [['fade',x],['held',y]]){
    request(t,role+'@'+index)
    request(back(t,1),role+'-previous@'+index)
  }
}
for(const x of sampleDrops)request(x,'guard')
for(const x of charged)request(x,'funded')
const jobs=[]
for(const g of games){
  const all=inSample.has(pairByGame(g))
  const pick=[...desired.keys()].filter(x=>x.g===g)
  if(!all&&!pick.length)continue
  const max=all?g.turns.at(-1).p:Math.max(...pick.map(x=>x.p))
  const prefix=sum(g.turns,h=>h.p<=max&&h.a==='compact'?(h.n||0):0)
  const points=pick.sort((x,y)=>x.p-y.p).map(x=>{
    const {boost,price,tm,soft,hard}=funds.get(x)
    const unscaled=x.drop?Math.min(3,.15*x.tm/x.t,.9*x.hard/x.t):3
    const ratio=boost?Math.min(3,price/x.t):unscaled
    const roles=desired.get(x)
    const cap=roles.some(t=>t==='guard'||t==='funded')?Math.max(x.n,Math.floor(ratio*x.n/256)*256):0
    const triple=roles.some(t=>t.includes('@'))?Math.floor(3*x.n/256)*256:0
    return {ply:x.p,roles,n:x.n,move:x.m,cap,triple}
  })
  const cost=prefix+sum(points,x=>x.cap+(x.triple!==x.cap?x.triple:0))
  jobs.push({id:g.set+'/'+g.round,all,max,prefix,cost,points})
}
const schedule={network:weight,pairs:[...inSample],jobs}
function describe(xs){
   return {n:xs.length,games:once(xs).length,wdl:wdl(once(xs)),sec:time(xs),medianSecLeft:small(med(xs.map(x=>x.tm))/1000,3),
     medians:['p','c','d','grade','prior','prev','s','next','o','r','t'].map(k=>small(med(xs.map(x=>x[k])),2)),
     priorOpponentLow:subset(xs,x=>low(x.o)),priorOpponentZero:subset(xs,x=>x.o===0),bothAhead:subset(xs,x=>x.o>=25),
     thenLow:subset(xs,x=>x.o>=25&&low(x.r)),currentZero:subset(xs,x=>x.s===0),guard:subset(xs,x=>x.drop),revisit:subset(xs,x=>givesRepeat(x)),
     untilEnd:med(xs.map(x=>x.g.turns.length-x.i)),endings:Object.fromEntries([...new Set(xs.map(x=>x.g.why))].map(k=>[k,subset(xs,x=>x.g.why===k)]))}
}
const counts={games:games.length,turns:sum(games,g=>g.turns.length),full:describe(active),drops:describe(active.filter(x=>x.drop)),
  fade:describe(fall),previous:describe(prior(fall)),held:describe(held),heldPrevious:describe(prior(held)),
  distances:['prior','prev','c','tm','p','grade'].map(k=>small(med(fits.map(([a,b])=>Math.abs(a[k]-b[k]))),2)),
  retentionMedian:small(med(fits.map(x=>x[2])),3),sample:describe(sample),sampleDrops:describe(sampleDrops),charged:describe(charged),
  budget:result,subsetBudget:allocation(sample).result,targets:desired.size,histories:jobs.length,estimate:sum(jobs,j=>j.cost)}

emit('counts.json',counts)
emit('targets.json',schedule)
console.log(counts.histories,counts.targets,counts.estimate)
