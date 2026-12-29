header.insertAdjacentHTML('afterbegin','<span style="display:flex;align-items:center;gap:4px;font:bold 14px Arial,sans-serif"><svg width="26" height="20" viewBox="0 0 32 18" aria-hidden="true"><rect x="1" y="2" width="25" height="14" rx="2" stroke="black" fill="none" stroke-width="2"/><path d="M28 6h3v6h-3z"/><text x="10" y="14" font-size="14">?</text></svg>電量未取得</span>')
main.insertAdjacentHTML('beforeend','<div id="strip"><section><button id="place" style="height:32px;border:1px solid;font-weight:bold" aria-label="選擇預報縣市"></button><small>v.0.1.10</small><a href="https://open-meteo.com/" target="_blank">Open-Meteo</a></section><div id="forecast">讀取中…</div></div>')
const endpoint='https://api.open-meteo.com/v1/forecast?latitude=25.04&longitude=121.56&daily=weather_code,temperature_2m_max,temperature_2m_min,rain_sum,showers_sum&timezone=Asia%2FTaipei&forecast_days=4'
const taipei=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Taipei'})
function condition(c){
 if(c===0)return '晴'
 if(c<=2)return '多雲'
 if(c===3)return '陰'
 if(c<=48)return '霧'
 if(c<=57)return '毛毛雨'
 if(c<=67)return c===61?'小雨':c===63?'中雨':'大雨'
 if(c<=77||c===85||c===86)return '雪'
 return c<90?'陣雨':'雷雨'
}
function symbol(path,size=24){
 return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="'+path+'"/></svg>'
}
const thermometer=symbol('M13 18V6a3 3 0 0 1 6 0v12a6 6 0 1 1-6 0M16 12v13M22 7h4M22 12h3')
const drop=symbol('M16 3Q6 16 6 20a10 10 0 0 0 20 0Q26 16 16 3ZM11 20q0 4 4 5',20)
function sky(c){
 const sun='M10 16a6 6 0 1 0 12 0a6 6 0 1 0-12 0M16 2v4M16 26v4M2 16h4M26 16h4M6 6l3 3M23 23l3 3M6 26l3-3M23 9l3-3'
 const cloud='M8 20a6 6 0 0 1 0-12a9 9 0 0 1 17 2a5 5 0 0 1 0 10Z'
 if(c===0)return symbol(sun,30)
 if(c<=2)return symbol('M4 16a5 5 0 0 1 9-5M8 2v3M1 7l2 2M15 5l-2 2M9 26a5 5 0 0 1 0-10a8 8 0 0 1 15 1a4.5 4.5 0 0 1 0 9Z',30)
 if(c===3)return symbol(cloud,30)
 if(c<=48)return symbol('M6 6h20M2 12h18M25 12h5M5 18h22M2 24h8M15 24h14',30)
 if(c>=95)return symbol(cloud+'M17 21l-4 5h6l-4 5',30)
 if((c>=71&&c<=77)||c===85||c===86)return symbol(cloud+'M10 25l4 4m0-4l-4 4M20 25l4 4m0-4l-4 4',30)
 return symbol(cloud+'M10 24l-2 5M17 24l-2 5M24 24l-2 5',30)
}

function renderWeather(d){
 if(d?.time?.[0]!==taipei())return false
 let html=''
 for(let i=0;i<4;i++){
 const date=d.time[i],lo=d.temperature_2m_min[i],hi=d.temperature_2m_max[i],code=d.weather_code[i]
 if(!date||![lo,hi,code].every(Number.isFinite))return false
 const weekday='日一二三四五六'[new Date(date+'T12:00:00+08:00').getUTCDay()]
 const rain=d.rain_sum?.[i],showers=d.showers_sum?.[i]
 if(![rain,showers].every(Number.isFinite))return false
 const mm=Math.round((rain+showers)*10)/10
 html+='<div><span>'+(i?date.slice(5).replace('-','/'):'今天')+' 週'+weekday+'</span><strong>'+sky(code)+condition(code)+'</strong><b>'+thermometer+Math.round(lo)+'–'+Math.round(hi)+'°C</b><span title="預估日雨量">'+drop+mm+' mm</span></div>'
 }
 $('forecast').innerHTML=html
 return true
}
const picker=document.createElement('dialog')
picker.style.cssText='position:absolute;inset:0;width:530px;padding:20px;border:3px solid;background:white'
main.append(picker)
picker.innerHTML='<section><strong>四日預報・選擇地區</strong><button id="closePlace">關閉 ×</button></section><div id="places" style="display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin:14px 0"></div><small>梅山鄉採梅北村，嘉義縣採太保市。</small>'
$('place').onclick=()=>picker.show()
$('closePlace').onclick=()=>picker.close()
let cities,serial=0
async function refreshWeather(){
 const city=localStorage.getItem('weather-location-v2')||'嘉義縣梅山鄉'
 const name=Object.hasOwn(cities,city)?city:'嘉義縣梅山鄉'
 const [lat,lon]=cities[name],key='rain-weather:'+name,request=++serial
 $('place').textContent=name+' ▾ 四日預報'
 for(const b of $('places').children)b.className=b.textContent===name?'black':''
 const cached=JSON.parse(localStorage.getItem(key)||'null')
 if(!renderWeather(cached?.daily))$('forecast').textContent='讀取中…'
 else if(Date.now()-cached.at<3600000)return
 const api=new URL(endpoint)
 api.searchParams.set('latitude',lat)
 api.searchParams.set('longitude',lon)
 try{
 const daily=(await (await fetch(api,{signal:AbortSignal.timeout(5500)})).json()).daily
 if(request!==serial)return
 if(renderWeather(daily)){localStorage.setItem(key,JSON.stringify({daily,at:Date.now()}));return}
 }catch{}
 if(request!==serial||renderWeather(cached?.daily))return
 try{
 const data=await (await fetch('forecast.json')).json()
 if(request!==serial||renderWeather(data[name]))return
 }catch{}
 if(request===serial)$('forecast').textContent='暫時無法取得預報'
}
fetch('cities.json').then(r=>r.json()).then(data=>{
 cities=data
 Object.keys(cities).forEach((name,i)=>{
 const b=document.createElement('button')
 b.textContent=name
 b.style.border='1px solid'
 if(i===0)b.style.gridColumn='span 2'
 b.onclick=()=>{picker.close();localStorage.setItem('weather-location-v2',name);refreshWeather()}
 $('places').append(b)
 })
 refreshWeather()
 addEventListener('storage',e=>{if(e.key==='weather-location-v2')refreshWeather()})
 setInterval(refreshWeather,900000)
})
