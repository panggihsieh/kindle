const assert=require('node:assert/strict')
const test=require('node:test')
const fs=require('node:fs')
const vm=require('node:vm')

function prepare(store=new Map()){
  const context={
    localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},
    get:(key,fallback)=>fallback,put:()=>{},id:()=>({addEventListener(){}}),
    idx:0,vol:55,playing:false,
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
    page:text=>context.menu=text,radio:()=>{},readWifi:()=>{}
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

test('failed stations rotate once in star order, wrap and stop',()=>{
  const a=prepare()
  for(const name of ['D','B','C'])a.plays.toggleStar(name)
  const commands=[]
  a.put=(key,value)=>{if(key==='radio')commands.push(value.split(',')[1])}
  a.idx=1;a.playing=true;a.send('play')
  const first=a.sent
  function report(state,i=a.idx,stamp=a.sent){a.radioStatus(state,i,stamp);a.readRadio(false)}
  report('retry')
  report('failed')
  report('failed',1,first)
  report('failed',0)
  assert.equal(a.playing,true)
  assert.equal(a.idx,2)
  report('failed')
  report('failed')
  report('failed')
  assert.deepEqual(commands,['1','2','3'])
  assert.equal(a.playing,false)
})

test('nonstar failure selects first favorite and successful playback stays there',()=>{
  const a=prepare()
  a.plays.toggleStar('C');a.plays.toggleStar('B')
  a.playing=true;a.send('play')
  function report(state){a.radioStatus(state,a.idx,a.sent);a.readRadio(false)}
  report('failed')
  assert.equal(a.idx,2)
  const stamp=a.sent
  for(const state of ['connecting','retry','playing','playing','alarm','playing'])report(state)
  assert.equal(a.sent,stamp)
  assert.equal(a.idx,2)
  report('failed')
  assert.equal(a.idx,1)
  a.toggle()
  report('failed')
  assert.equal(a.idx,1)
  assert.equal(a.playing,false)
})

test('no favorites or a lone failed favorite cannot loop',()=>{
  for(const lone of [true,false]){
    const a=prepare()
    if(lone)a.plays.toggleStar('A')
    a.playing=true;a.send('play')
    a.radioStatus('failed',0,a.sent);a.readRadio(false)
    assert.equal(a.playing,false)
    assert.equal(a.idx,0)
  }
})

test('the timer goes with every play command, and leaving work hours never starts the sound',()=>{
  const a=prepare(), stored={}
  a.put=(key,value)=>{stored[key]=value}
  const timer=()=>stored.radio.split(',')[4]
  a.setTimer(2)
  assert.equal(stored.timer,'2')
  assert.equal(stored.radio,undefined)
  a.toggle()
  const stamp=a.sent
  assert.equal(stored.radio,`play,0,55,${stamp},2`)
  a.setTimer(4)
  assert.equal(stored.radio,`play,0,55,${stamp},4`)
  a.setTimer(4)
  assert.equal(stored.radio,`play,0,55,${stamp}`)
  a.setTimer(0)
  assert.equal(timer(),'work')
  a.radioStatus('waiting',0,stamp)
  a.setTimer(1)
  assert.match(stored.radio,/^stop,0,55,\d+$/)
  assert.equal(a.playing,false)
  assert.equal(stored.timer,'1')
})

test('a station from the list plays outside work hours, the play button waits',()=>{
  const a=prepare(), stored={}
  a.put=(key,value)=>{stored[key]=value};a.home=()=>{}
  a.setTimer(0)
  a.toggle()
  assert.match(stored.radio,/^play,0,55,\d+,work$/)
  a.choose(2)
  assert.match(stored.radio,/^play,2,55,\d+,work,now$/)
  a.change(1)
  assert.match(stored.radio,/,work,now$/)
  a.toggle();a.toggle()
  assert.match(stored.radio,/^play,\d,55,\d+,work$/)
  a.choose(1);a.setTimer(1)
  assert.match(stored.radio,/^play,1,55,\d+,1$/)
  a.setTimer(0)
  assert.match(stored.radio,/,work$/)
})

test('the Wi-Fi icon is renewed when a waiting radio starts by itself',()=>{
  const a=prepare()
  let reads=0
  a.readWifi=()=>reads++
  a.workStart=()=>'08:00'
  a.radio=()=>{a.readRadio.shown=a.mode+a.radioText()+a.program()}
  a.playing=true;a.send('play')
  for(const [state,expected] of [['waiting',1],['waiting',1],['connecting',2],['playing',3],['playing',3]]){
    a.radioStatus(state,0,a.sent);a.readRadio(false)
    assert.equal(reads,expected,state)
  }
})

test('show when the next work hours begin',()=>{
  const a=prepare()
  a.days='日一二三四五六';a.pad=n=>(n<10?'0':'')+n
  // 2026-12-28 is a Monday. The page keeps local time in the UTC fields.
  for(const [day,time,expected] of [[28,'06:30','08:00'],[28,'12:00','13:30'],[28,'17:00','週二 08:00'],
    [29,'07:59','08:00'],[32,'17:00','週一 08:00'],[33,'09:00','週一 08:00'],[34,'23:59','週一 08:00']]){
    const [h,m]=time.split(':');a.now=()=>new Date(Date.UTC(2026,11,day,h,m))
    assert.equal(a.workStart(),expected)
  }
})
