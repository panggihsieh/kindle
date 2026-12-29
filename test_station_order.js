const assert=require('node:assert/strict')
const test=require('node:test')
const fs=require('node:fs')
const vm=require('node:vm')

function prepare(store=new Map()){
  const context={
    localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},
    get:(key,fallback)=>fallback,put:()=>{},id:()=>({addEventListener(){}}),
    idx:0,playing:false,
    document:{addEventListener(){},createElement(){return {}},body:{appendChild(s){s.parentNode={removeChild(){}};s.onload()}}}
  }
  vm.createContext(context)
  const html=fs.readFileSync('dist/meishan/index.html','utf8')
  const begin=html.indexOf('function stationOrder(')
  const end=html.indexOf('var bell=get(',begin)
  assert(begin>=0 && end>begin,'Run build_kindle_app.py first')
  vm.runInContext(html.slice(begin,end),context)
  Object.assign(context,{
    names:['A','B','C','D'],group:[0,1,0,1],groups:['G1','G2'],regions:['','','',''],
    page:text=>context.menu=text,radio:()=>{}
  })
  return context
}

test('count only successful, distinct playback commands; keep station IDs and order ties',()=>{
  const store=new Map(), app=prepare(store)
  function notify(index,stamp,state){
    Object.assign(app,{idx:index,sent:stamp,mode:'play',playing:true})
    app.radioStatus(state,index,stamp)
    app.readRadio(false)
  }
  for(const state of ['failed','testing','connecting','retry','alarm'])notify(0,10,state)
  assert.equal(store.has('msStationPlays'),false)
  for(const state of ['playing','playing','retry','playing','alarm','playing'])notify(2,11,state)
  notify(1,12,'playing')
  notify(3,13,'playing')
  notify(3,14,'playing')
  const restored=prepare(store)
  restored.stations()
  assert.deepEqual([...restored.plays.rank(restored.names).frequent],[3,1,2])
  assert.deepEqual([...restored.menu.matchAll(/choose\((\d+)\)/g)].map(m=>m[1]),['3','1','2'])
  restored.stations(0)
  assert(restored.menu.indexOf('choose(2)')<restored.menu.indexOf('choose(0)'))
  assert.deepEqual(restored.names,['A','B','C','D'])
  assert.deepEqual([...restored.plays.rank(['D','B','A']).order],[0,1,2])
})

test('skip stale events, preserve original order and keep desktop counts separate',()=>{
  const app=prepare()
  Object.assign(app,{mode:'play',playing:true,sent:12,idx:2})
  app.radioStatus('playing',1,12)
  app.readRadio(false)
  app.radioStatus('playing',2,11)
  app.readRadio(false)
  app.stationOrder('desktopStationPlays').played('C',12)
  assert.deepEqual([...app.plays.rank(app.names).frequent],[])
  assert.deepEqual([...app.plays.rank(app.names).order],[0,1,2,3])
  app.stations()
  assert(!app.menu.includes('常聽'))
})

test('favorites persist in star order and do not change station IDs',()=>{
  const store=new Map(), a=prepare(store)
  a.plays.toggleStar('D')
  a.plays.toggleStar('B')
  a.plays.played('A',20)
  const b=prepare(store), p=b.plays
  assert.equal(p.initial(b.names,0),3)
  assert.deepEqual([...p.rank(b.names).order],[3,1,0,2])
  assert.equal(p.step(b.names,3,1),1)
  assert.equal(p.step(b.names,1,1),0)
  assert.equal(p.step(b.names,3,-1),2)
  b.stations()
  assert.match(b.menu,/★ 收藏/)
  b.starStation(3,-2,0)
  b.starStation(1,-2,0)
  assert(!b.menu.includes('★ 收藏'))
  assert.equal(p.initial(b.names,2),2)
  assert.deepEqual(b.names,['A','B','C','D'])
})
