"""Build the standalone Kindle app into dist/ (copy its contents to the Kindle root)."""
import datetime as dt
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import build_touch as bt
from clock_icons import encoded

LUNAR_DAYS = 365 * 5
OUT = Path('dist')

WEATHER_JS = '''// Wi-Fi sleeps while no radio plays. radio.sh wakes it once an hour for the forecast and
// lets it sleep again as soon as "fetched" changes.
var wifiAsleep=false,asked=0;
function checkWeather(){
var t=+new Date(),age=t-Number(get('fetched','0'));
if(wifiAsleep||age>=0&&age<3540000||Math.abs(t-asked)<120000)return;
asked=t;refresh()}
function refresh(){
var x=new XMLHttpRequest(),names=boot.places;x.open('GET',boot.api,true);x.onreadystatechange=function(){if(x.readyState!==4)return;try{
var a=JSON.parse(x.responseText),i;if(a.length!==names.length)throw Error();
for(i=0;i<names.length;i++)boot.weather[names[i]]=a[i].daily;
put('forecast',JSON.stringify(boot.weather));put('fetched',+new Date());weather();id('info').innerHTML=''
}catch(e){if(!wifiAsleep)id('info').innerHTML='無法更新預報，請確認 Wi-Fi'}fit()};x.send(null)}
try{var saved=JSON.parse(get('forecast','null'));if(saved)boot.weather=saved}catch(e){}
try{kindle.appmgr.ongo=function(){kindle.chrome.setTitleBar('','日曆電台')}}catch(e){}
'''

# E-ink: solid black, heavier strokes, no line across the digits, no stray button edges.
CLEAR_CSS = '''#now{display:inline-block;width:340px;height:56px;margin-left:8px;overflow:hidden;vertical-align:middle;text-align:left;font-weight:bold;font-size:28px;line-height:28px;word-wrap:break-word}#app{position:absolute;left:2px;top:0;margin:0}#time i{display:none}#time b{background:#000}.bare{background:none;-webkit-appearance:none;-webkit-border-image:none}
#grid td,#forecast td,#vol,#state,small,#info,#level{font-weight:bold}#head td:last-child{font-size:15px;font-weight:bold}
#head td{vertical-align:middle}
#head td:first-child button,#wifi{font:bold 15px Arial,sans-serif;white-space:nowrap;vertical-align:middle}
#level{font-size:22px;vertical-align:middle}#level small{font-size:17px}#battery{display:inline-block;position:relative;vertical-align:middle;width:24px;height:24px;line-height:0}
#battery i{position:absolute;left:3px;top:8px;height:8px;background:black}
#fill{border:0}.vb{min-width:88px;height:52px;padding:4px 12px;vertical-align:middle}#meter{width:210px;height:16px;margin:0 10px}#vol{display:inline-block;width:56px}
#music #bell{font:bold 15px/17px Arial,sans-serif;min-width:62px;height:56px;padding:0 5px;margin-right:8px;vertical-align:middle;touch-action:manipulation}
#music #fav{width:58px;height:56px;padding:0;margin-right:8px;font-size:32px;line-height:1;vertical-align:middle;touch-action:manipulation}
#music #fav+button{vertical-align:middle;min-width:112px;height:56px;font-size:22px;font-weight:bold;touch-action:manipulation}
#music #station,#music #state{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#music #state{height:26px;line-height:26px}#music #station{height:44px;line-height:44px;cursor:pointer;touch-action:manipulation}
#timers{margin-top:6px;white-space:nowrap}#timers button{width:17%;height:46px;padding:0;margin:0 1%;vertical-align:middle;touch-action:manipulation}.full #timers{display:none}
#extra #tabs{margin:6px 0}#extra #tabs button{min-width:84px;font-weight:bold;font-size:18px}
#extra td button.star{width:19%;font-size:26px;margin:3px 0;vertical-align:middle;min-height:54px}
#extra td button.tune{width:77%;margin:3px 1%;vertical-align:middle;min-height:54px;white-space:normal}
#extra #bells td{padding:3px 0;vertical-align:middle}#extra #bells td:first-child{width:61%}#extra #bells button{width:auto;min-width:54px;margin:2px;padding:4px 7px;font-size:18px}#bells strong{font-size:27px}
#ring{position:fixed;top:0;left:0;width:100%;height:100%;background:#fff;z-index:8;text-align:center;font-size:30px}#ring div{font:bold 130px Arial}#ring button{margin-top:40px;font-size:44px;font-weight:bold;padding:26px 60px;background:#000;color:#fff}
#flash{position:fixed;top:0;left:0;width:100%;height:100%;background:#000;z-index:9}
'''

# Turning the whole screen black for a moment clears e-ink ghosting.
FLASH_JS = '''function flash(){
var f=document.createElement('div');f.id='flash';document.body.appendChild(f);
setTimeout(function(){f.parentNode.removeChild(f)},500)}
'''

# Replaces the simulated radio. Commands go to radio.sh through localStorage and
# its answers come back as radio.js; "stamp" pairs an answer with its command.
RADIO_JS = '''var names=__NAMES__,regions=__REGIONS__,groups=__GROUPS__,group=__GROUP__,verifiedCount=__VERIFIED_COUNT__,titles=__TITLES__;
// Migrate the v0.4.0 station number once. Store the name across future reorders.
var savedStation=get('stationName','');
idx=savedStation?names.indexOf(savedStation):[10].indexOf(idx);
if(idx<0||idx>=names.length)idx=0;
if(!savedStation)put('stationName',names[idx]);
// Limits for listening, see radio.sh: work hours, or 1 to 4 hours and then stop.
// direct: a station picked from the list plays now, also outside work hours; ▶ waits for them.
var direct=false,timer=get('timer',''),timers=['work','1','2','3','4'];
function setTimer(i){
var waiting=mode==='play'&&audio&&audio.stamp===sent&&audio.state==='waiting';
timer=timer===timers[i]?'':timers[i];put('timer',timer);direct=false;
// Leaving work hours outside of them stops the radio; a setting must not start the sound.
if(waiting){playing=false;send('stop')}
else{if(playing&&mode==='play'){polls=0;put('radio',order('play',vol))}radio()}}
function showTimers(){
var b=id('timers').getElementsByTagName('button'),i,on;
for(i=0;i<5;i++){on=timer===timers[i]?'on':'';
if(b[i]._on===on)continue;
b[i]._on=b[i].className=on;b[i].setAttribute('aria-pressed',on?'true':'false');
b[i].innerHTML=icon('timer'+i+on,80,40)}}
// Start of the next work hours, for the time the radio waits.
function workStart(){
var d=now(),day=d.getUTCDay(),t=d.getUTCHours()*60+d.getUTCMinutes(),today=day>0&&day<6;
if(today&&t<480)return '08:00';
if(today&&t<810)return '13:30';
do day=(day+1)%7;while(day===0||day===6);
return '週'+days.charAt(day)+' 08:00'}
var audio=null,sent=0,polls=0,volTimer=null,mode='',plays=stationOrder('msStationPlays');
idx=plays.initial(names,idx);
function radioStatus(state,i,stamp){audio={state:state,idx:i,stamp:stamp}}
// Programme or song as sent by the station, else the episode of a podcast.
var nowTitle='';
function radioTitle(t){try{nowTitle=decodeURIComponent(t)}catch(e){nowTitle=''}}
function program(){
var t=mode==='play'&&audio&&audio.stamp===sent&&audio.idx===idx&&audio.state==='playing'?nowTitle||titles[idx]||'':'';
return t===names[idx]?'':t}
// Type and country, station name and programme, each as large as its place allows. The
// places keep their height, so the page stays still when the station changes.
function largest(e,size,least){
e.style.fontSize=size+'px';
while(e.scrollWidth>e.clientWidth&&size>least)e.style.fontSize=--size+'px'}
// The programme gets two lines beside the buttons. Its text comes from outside, so it is
// never used as HTML.
function showRadio(){
largest(id('state'),23,14);largest(id('station'),38,22);
var n=id('now'),t=program(),k=t.length,size=28,b=id('controls').getElementsByTagName('button'),w=id('controls').clientWidth-28,i;
for(i=0;i<b.length;i++)w-=b[i].offsetWidth+6;
n.style.width=(w=Math.max(300,w))+'px';
while(n.offsetTop>b[1].offsetTop+b[1].offsetHeight-6&&w>200)n.style.width=(w-=15)+'px';
n.style.fontSize=n.style.paddingTop='';
n.innerHTML='';n.appendChild(document.createTextNode(t));
while(n.scrollHeight>n.clientHeight+3&&size>21)n.style.fontSize=--size+'px';
while(n.scrollHeight>n.clientHeight+3&&k>8){k-=4;n.firstChild.nodeValue=t.substring(0,k)+'…'}
// A single line goes in the middle, level with the buttons.
n.style.height='auto';i=n.offsetHeight;n.style.height='';n.style.paddingTop=i<40?'14px':''}
function radioText(){
if(!mode)return '已停止';
if(!audio||audio.stamp!==sent)return +new Date()-sent>15000?'播放程式沒有回應':'連線中…';
if(audio.state==='waiting')return '等待 '+workStart();
return {muted:'靜音',connecting:'連線中…',playing:'播放中',testing:'喇叭測試中',retry:'重新連線中…',alarm:'鬧鐘響鈴中',failed:'無法播放，請換台或檢查 Wi-Fi'}[audio.state]||'已停止'}
function radio(){
readRadio.shown=mode+radioText()+program();
var s;
id('station').innerHTML=names[idx];
var fav=plays.starred(names[idx]);id('fav').innerHTML=fav?'★':'☆';id('fav').className=fav?'on':'';
id('fav').setAttribute('aria-label',fav?'取消收藏':'加入收藏');
id('state').innerHTML=(idx>=verifiedCount?'待驗證 · ':'')+groups[group[idx]]+(regions[idx]?' · '+regions[idx]:'')+' / '+radioText();
id('play').innerHTML=playing?'Ⅱ':'▶';
showRadio();updateVolume();showTimers();showLevel();
// Refit only when the station name takes more or fewer lines, not on every status change.
s=id('station').offsetHeight;if(s&&Math.abs(s-stationHeight)>6){stationHeight=s;fit()}}
// Keep a single pass through favorites for each user play request.
var attempted={};
function nextFavorite(){
var list=plays.rank(names).favorites,start=list.indexOf(idx),j,candidate;
attempted[idx]=true;
for(j=1;j<=list.length;j++){
 candidate=list[(start+j)%list.length];
 if(!attempted[candidate]){
  idx=candidate;put('stationName',names[idx]);send('play',vol,true);return true
 }
}
return false}
function send(a,v,continuing){
if(!continuing)attempted={};
sent=Math.max(+new Date(),sent+1);polls=0;mode=a==='stop'?'':a;put('radio',order(a,v===undefined?vol:v));radio()}
function order(a,v){return a+','+idx+','+v+','+sent+(a==='play'&&timer?','+timer+(direct&&timer==='work'?',now':''):'')}
function toggle(){playing=!playing;direct=false;send(playing?'play':'stop')}
var previewVoice=null;
function testSound(){
playing=false;
if(location.protocol==='http:'||location.protocol==='https:'){
 if(previewVoice)previewVoice.pause();
 previewVoice=new Audio('test.mp3');
 previewVoice.volume=vol/100;
 previewVoice.onerror=function(){id('state').innerHTML='測試音檔播放失敗'};
 previewVoice.onended=function(){radio()};
 home();id('state').innerHTML='喇叭測試中';
 previewVoice.play();return}
send('test');home()}
function hear(k){playing=false;send(k,bell[1])}
// Use the rendered width so this also works with the clock's scaled layout.
(function(){
 var slider=id('volumeTouch'),dragging=false;
 function move(e){
  if(!dragging)return;
  e.preventDefault();
  var x=(e.touches?e.touches[0]:e).clientX,r=id('meter').getBoundingClientRect();
  var next=Math.max(0,Math.min(100,Math.round(100*(x-r.left)/(r.right-r.left))));
  if(next!==vol)volume(next-vol)
 }
 function start(e){dragging=true;move(e)}
 function end(){dragging=false}
 slider.addEventListener('touchstart',start,false);
 slider.addEventListener('touchmove',move,false);
 slider.addEventListener('touchend',end,false);
 slider.addEventListener('touchcancel',end,false);
 slider.addEventListener('mousedown',start,false);
 document.addEventListener('mousemove',move,false);
 document.addEventListener('mouseup',end,false)
})();
// Acts when the finger comes down. The browser drops the click of a tap that moves a
// little or follows another one quickly, and then the button seems dead.
function press(b,act){
 var touched=0,done=false;
 function down(e){
  if(e.type==='touchstart')touched=+new Date();
  else if(+new Date()-touched<1000)return;
  done=true;act()
 }
 b.addEventListener('touchstart',down,false);
 b.addEventListener('mousedown',down,false);
 // The click of a press that has already acted; a click alone comes from a keyboard.
 b.onclick=function(){if(done)done=false;else act()}}
function volume(n){adjustVolume(n);
// Same stamp as the running station: radio.sh then only changes the volume.
if(playing){clearTimeout(volTimer);volTimer=setTimeout(function(){if(playing)put('radio',order('play',vol))},300)}}
function change(n){idx=plays.step(names,idx,n);put('stationName',names[idx]);if(playing)send('play');else radio()}
function choose(i){idx=i;put('stationName',names[idx]);playing=true;direct=true;send('play');home()}
function readRadio(first){
var s=document.createElement('script');
s.onload=s.onerror=function(){
s.parentNode.removeChild(s);
if(first&&!sent&&audio&&names[audio.idx]&&/connecting|playing|retry|muted|waiting/.test(audio.state)){sent=audio.stamp;playing=true;mode='play';idx=audio.idx}
if(mode==='play'&&playing&&audio&&audio.stamp===sent&&audio.idx===idx){
 if(audio.state==='playing'){attempted={};plays.played(names[idx],sent)}
 if(audio.state==='failed'&&nextFavorite())return
}
if(mode&&audio&&audio.stamp===sent&&audio.idx===idx&&/stopped|failed/.test(audio.state)){playing=false;if(audio.state==='stopped')mode=''}
// The radio wakes Wi-Fi, so a new state is also the time to renew its icon.
if(mode+radioText()+program()!==readRadio.shown){radio();readWifi()}};
s.src='radio.js?'+(+new Date());document.body.appendChild(s)}
function pollRadio(){
if(!mode||(audio&&audio.stamp===sent&&audio.state==='failed'))return;
polls++;if(polls<30||polls%5===0)readRadio();
// A sign of life for radio.sh, so its log can tell a frozen page from a radio problem.
if(polls%15===1)try{localStorage.setItem('msbeat',Math.round(+new Date()/1000))}catch(e){}}
function starNow(){plays.toggleStar(names[idx]);radio()}
function starStation(i,g,offset){
plays.toggleStar(names[i]);radio();stations(g,offset)}
function stations(g,offset){
var ranked=plays.rank(names),hasTop=groups.length>1&&ranked.frequent.length;
if(g===undefined||g===-2&&!ranked.favorites.length)g=ranked.favorites.length?-2:hasTop?-1:group[idx];
offset=offset||0;
if(offset>=ranked.favorites.length)offset=Math.max(0,offset-6);
var s='<h2>選擇電台</h2><p id="tabs">',i,j,n=0,order=g===-2?ranked.favorites.slice(offset,offset+6):g===-1?ranked.frequent:ranked.order;
if(ranked.favorites.length)s+='<button class="'+(g===-2?'on':'')+'" onclick="stations(-2)">★ 收藏</button>';
if(hasTop)s+='<button class="'+(g===-1?'on':'')+'" onclick="stations(-1)">常聽</button>';
for(i=0;i<groups.length;i++)s+='<button class="'+(i===g?'on':'')+'" onclick="stations('+i+')">'+groups[i]+'</button>';
s+='</p><table><tr>';
for(j=0;j<order.length;j++){
i=order[j];if(g>=0&&group[i]!==g)continue;
if(n&&n%2===0)s+='</tr><tr>';n++;
s+='<td><button class="star" aria-label="'+(plays.starred(names[i])?'取消收藏':'加入收藏')+'" onclick="starStation('+i+','+g+','+offset+')">'+(plays.starred(names[i])?'★':'☆')+'</button><button class="tune '+(i===idx?'on':'')+'" onclick="choose('+i+')">'+(regions[i]?regions[i]+' · ':'')+names[i]+(i>=verifiedCount?'<br><small>待驗證</small>':'')+'</button></td>'}
s+=(n%2?'<td></td>':'')+'</tr></table>';
if(g===-2&&offset)s+='<button onclick="stations(-2,'+(offset-6)+')">上一頁</button>';
if(g===-2&&offset+6<ranked.favorites.length)s+='<button onclick="stations(-2,'+(offset+6)+')">下一頁</button>';
page(s+'<p>點 ☆ 收藏，點台名播放。收藏台優先。</p><button onclick="testSound()">測試喇叭（女生）</button>')}
'''

# Alarm settings are kept as one string that radio.sh reads and rings by itself, see
# the top of radio.sh. The page only edits it and shows a stop button while ringing.
ALARM_JS = '''// Every alarm is a bird call; "i" is left from the time when insects could be chosen.
var bell=get('alarm','0b,70,0630b0,0700b0,2200b0').replace(/i/g,'b').split(','),rung='',ringEnd=0;
function saveBell(){put('alarm',bell.join(','));showBell();alarms()}
function setBell(i,at,c){bell[i]=bell[i].substring(0,at)+c+bell[i].substring(at+1);saveBell()}
function moveBell(i,n){var t=(Number(bell[i].substring(0,2))*60+Number(bell[i].substring(2,4))+n+1440)%1440;bell[i]=pad(Math.floor(t/60))+pad(t%60)+bell[i].substring(4);saveBell()}
function bellVolume(n){bell[1]=Math.min(100,Math.max(10,Number(bell[1])+n));saveBell()}
function pick(i,at,c,label){return '<button class="'+(bell[i].charAt(at)===c?'on':'')+'" onclick="setBell('+i+','+at+',\\''+c+'\\')">'+label+'</button>'}
function showBell(){
var s=[],i;for(i=2;i<5;i++)if(bell[i].charAt(5)==='1')s.push(bell[i].substring(0,2)+':'+bell[i].substring(2,4));
s.sort();id('bell').innerHTML=icon('bell',32)+'<br>'+(s.length?s[0]+(s.length>1?' 等'+s.length+'個':''):bell[0].charAt(0)!=='0'?'整點報時':'鬧鐘')}
function alarms(){
var s='<h2>鬧鐘</h2><table id="bells"><tr><td colspan="2">整點報時 '+pick(0,0,'0','關')+pick(0,0,'1','7–22 時')+pick(0,0,'2','全天')+' <strong>鳥叫</strong></td></tr>',i,on;
for(i=2;i<5;i++){on=bell[i].charAt(5)==='1';
s+='<tr><td><button onclick="moveBell('+i+',-60)">−時</button><button onclick="moveBell('+i+',60)">＋時</button> <strong>'+bell[i].substring(0,2)+':'+bell[i].substring(2,4)+'</strong> <button onclick="moveBell('+i+',-5)">−分</button><button onclick="moveBell('+i+',5)">＋分</button></td>'
+'<td><strong>鳥叫</strong> <button class="'+(on?'on':'')+'" onclick="setBell('+i+',5,'+(on?0:1)+')">'+(on?'已開':'已關')+'</button></td></tr>'}
page(s+'</table><p><button class="on vb" onclick="bellVolume(-5)">'+icon('softer',62,40)+'</button> 鬧鐘音量 '+bell[1]+'% <button class="on vb" onclick="bellVolume(5)">'+icon('louder',62,40)+'</button></p><p><button onclick="hear(\\'birds\\')">試聽鳥叫</button></p><small>每天響一分鐘，聲音由小漸大。</small>')}
function checkBell(){
var d=now(),t=pad(d.getUTCHours())+pad(d.getUTCMinutes()),i,f=id('ring');
if(f&&+new Date()>ringEnd)f.parentNode.removeChild(f);
if(t===rung)return;
if(!rung){rung=t;return}
rung=t;
for(i=2;i<5;i++)if(bell[i].substring(0,4)===t&&bell[i].charAt(5)==='1'){
if(id('ring'))return;
ringEnd=+new Date()+64000;f=document.createElement('div');f.id='ring';
f.innerHTML='<p>'+icon('bell',150)+'</p><div>'+t.substring(0,2)+':'+t.substring(2)+'</div><button onclick="hush()">停止鬧鐘</button>';
document.body.appendChild(f);return}}
function hush(){put('radio','quiet,0,0,'+(+new Date()));var f=id('ring');if(f)f.parentNode.removeChild(f);flash()}
'''

FIT_JS = '''var stationHeight=0,refit=0,onKindle=location.protocol==='file:',screenSize=null,layouts=[];
// The Kindle's window size can change with the content. Once the page has settled, keep
// the size of the screen, or a return from another view would place the page off centre.
function windowSize(){return [Math.min(window.innerWidth||600,onKindle&&screen.width||9999),window.innerHeight||770]}
function settle(){if(onKindle)screenSize=windowSize()}
// Positions for looking into layout problems over USB: the first four and the latest ones.
function noteLayout(z,need){
if(!onKindle)return;
try{
var a=id('app').getBoundingClientRect(),t=id('time').getElementsByTagName('b'),b=document.body,s;
s=[view||id('app').className||'home',window.innerWidth,window.innerHeight,screen.width,b.clientWidth,b.scrollWidth,window.pageXOffset,Math.round(a.left),Math.round(a.right),t.length?Math.round(t[0].getBoundingClientRect().left):'',t.length?Math.round(t[3].getBoundingClientRect().right):'',Math.round(z*1000),t.length?Math.round(t[0].getBoundingClientRect().top):'',t.length?Math.round(t[0].getBoundingClientRect().bottom):'',Math.round(id('music').getBoundingClientRect().top),Math.round(id('weather').getBoundingClientRect().top),need[1]||'',need[2]||''].join(' ');
if(s===layouts[layouts.length-1])return;
layouts.push(s);if(layouts.length>16)layouts.splice(4,1);
localStorage.setItem('mslayout',layouts.join('|'));
if(view)return;
var ids=['date','cal','state','station','bell','fav','play','now','volumeTouch','mute','timers','city','forecast','app'],o=[full?'full':'home'],i,r;
for(i=0;i<ids.length;i++){r=id(ids[i]);if(r){r=r.getBoundingClientRect();o.push(ids[i]+' '+[r.left,r.top,r.right,r.bottom].map(Math.round).join(' '))}}
localStorage.setItem('msparts'+(full?1:0),o.join('|'))
}catch(e){}}
// Sizes the enlarged clock for a height; 0 removes the sizes again.
function sizeClock(height){
var time=id('time'),date=id('date'),dial=id('dial'),b=time.getElementsByTagName('b'),size,x,y;
time.style.height=time.style.webkitTransform=time.style.transform=date.style.fontSize=dial.style.width=dial.style.height='';
if(!height)return;
if(get('round','0')==='1'){
size=Math.max(200,Math.min(height-24,Math.floor(id('clock').offsetWidth*.57)-8));
dial.style.width=dial.style.height=size+'px';size=Math.floor(28*size/325)
}else size=Math.floor(36*height*.24/date.offsetHeight);
// The date must stay on its lines, whatever the month is called.
for(date.style.fontSize=size+'px';size>18&&date.scrollWidth>date.clientWidth;date.style.fontSize=size+'px')size--;
if(b.length<4||!b[0].offsetHeight)return;
// The digits fill the width and the height that is left above the date.
y=Math.max(b[0].offsetHeight,height-date.offsetHeight-26);
x=Math.min(2.4,(time.offsetWidth-2)/(b[3].offsetLeft+b[3].offsetWidth-b[0].offsetLeft));
time.style.height=y+8+'px';
time.style.webkitTransform=time.style.transform='scale('+x.toFixed(3)+','+(y/b[0].offsetHeight).toFixed(3)+')'}
var parts=['clock','music','weather'],zooms={};
// Lays the page out at a zoom; true if it is not too high. The enlarged clock needs three
// fifths, so there the radio and the weather may each fill one fifth. It must be measured
// at the real width: on a narrower page the Kindle's wider letters wrap the buttons.
function fits(z,w,h,big){
var a=id('app'),room=h/z,i,sum=0,n=[];
a.style.zoom=z;a.style.width=Math.floor(w/z)+'px';
if(!big)return a.offsetHeight<=room;
for(i=0;i<3;i++)sum+=n[i]=id(parts[i]).offsetHeight;
return a.offsetHeight-sum+5*Math.max(n[1],n[2])<=room}
function fit(){
var a=id('app'),size=screenSize||windowSize(),w=size[0]-4,h=size[1]-4,z,big=full&&!view,key,low,high;
var base=[[5,5],big?[2,2]:[7,7],[5,0]],need=[],share,rest,room,i;
sizeClock(0);id('now').style.width='';
for(i=0;i<3;i++)id(parts[i]).style.padding='';
if(view){a.style.zoom=1;a.style.width='580px';z=Math.max(.6,Math.min(1,w/580,h/a.offsetHeight))}
else{
// The largest size that fits. It is kept, so later calls need only one try.
key=[big?get('round','0'):'home',w,h].join();z=zooms[key]||Math.min(1,w/580);
if(!fits(z,w,h,big)){
for(low=.45,high=1,i=0;i<6;i++){z=(low+high)/2;if(fits(z,w,h,big))low=z;else high=z}
z=low}
zooms[key]=z}
a.style.zoom=z;a.style.width=Math.floor(w/z)+'px';
if(big){
rest=a.offsetHeight;
for(i=0;i<3;i++)rest-=need[i]=id(parts[i]).offsetHeight;
room=Math.floor(h/z)-rest;
share=[0,Math.max(need[1],Math.floor(room/5)),Math.max(need[2],Math.floor(room/5))];
share[0]=room-share[1]-share[2];
sizeClock(share[0]);need[0]=id('clock').offsetHeight;
for(i=0;i<3;i++){room=Math.max(-base[i][1],(share[i]-need[i])/2);id(parts[i]).style.padding=Math.floor(base[i][0]+room)+'px 0 '+Math.floor(base[i][1]+room)+'px'}}
showRadio();window.scrollTo(0,0);noteLayout(z,need)}
'''

# battery.sh writes battery.js, which calls battery(level, charging, unix time).
# A script tag is used because file:// pages may not be allowed to use XMLHttpRequest.
BATTERY_JS = '''var battSeen=0,batt=null;
// off and on: hours left without and with the radio, -1 while battery.sh still measures.
function battery(n,charging,t,off,on){
if(Math.abs(+new Date()/1000-t)>9000)return;
battSeen=t;batt=[n,charging,off,on];
id('battery').innerHTML=icon('battery',24)+'<i style="width:'+Math.round(15*n/100)+'px"></i>';
showLevel()}
function showLevel(){
if(!battSeen||!batt)return;
var left=batt[mode==='play'&&audio&&audio.stamp===sent&&audio.state==='playing'?3:2];
id('level').innerHTML=(batt[1]?'充電 ':'')+batt[0]+'%'+(batt[1]||left===undefined?'':'<small> '+(left<0?'估算中':left<1?'不到1時':'約'+left+'時')+'</small>')}
function readBattery(){
var s=document.createElement('script'),old=id('battjs');if(old)old.parentNode.removeChild(old);
if(battSeen&&Math.abs(+new Date()/1000-battSeen)>9000){battSeen=0;id('battery').innerHTML=icon('battery',24);id('level').innerHTML='讀取失敗'}
s.onload=s.onerror=function(){if(!battSeen)id('level').innerHTML='讀取失敗'};s.id='battjs';s.src='battery.js?'+(+new Date());document.body.appendChild(s)}
'''


def swap(html, old, new):
    if html.count(old) != 1:
        raise SystemExit('kindle.html changed, expected once: ' + old[:60])
    return html.replace(old, new)


def lunar_table(start):
    table = {}
    for i in range(LUNAR_DAYS):
        day = start + dt.timedelta(days=i)
        d = bt.LunarDate.from_solar_date(day.year, day.month, day.day)
        table[str(day)] = ('閏' if d.isLeapMonth else '') + '正二三四五六七八九十冬臘'[d.month - 1] + '月' + str(d.day) + '日'
    return table


def bold_logo():
    im = Image.new('L', (384, 72), 255)
    font = ImageFont.truetype('LXGWWenKaiTC-Medium.ttf', 53)
    ImageDraw.Draw(im).text((192, 36), '大南五甲邦基師', font=font, anchor='mm', fill=0, stroke_width=1, stroke_fill=0)
    return encoded(im)


def drawn(size, paint, invert=False):
    """Draws an icon at four times its size, for smooth edges."""
    im = Image.new('L', (size[0] * 4, size[1] * 4), 255)
    paint(ImageDraw.Draw(im))
    im = im.resize((size[0] * 2, size[1] * 2), Image.LANCZOS)
    return encoded(im.point(lambda v: 255 - v) if invert else im)


def speaker_icon(waves, plus):
    def paint(d):
        d.polygon([(6, 56), (34, 56), (72, 22), (72, 138), (34, 104), (6, 104)], fill=0)
        for i in range(waves):
            r = 26 + 24 * i
            d.arc([72 - r, 80 - r, 72 + r, 80 + r], -48, 48, fill=0, width=12)
        d.rectangle([178, 73, 242, 87], fill=0)
        if plus:
            d.rectangle([203, 48, 217, 112], fill=0)
    return drawn((62, 40), paint, invert=True)


def mute_icon(restore):
    def paint(d):
        d.polygon([(12, 56), (40, 56), (80, 22), (80, 138), (40, 104), (12, 104)], fill=0)
        if restore:
            for r in (32, 59, 86):
                d.arc((80-r, 80-r, 80+r, 80+r), -45, 45, fill=0, width=13)
        else:
            d.line((107, 49, 169, 111), fill=0, width=15)
            d.line((107, 111, 169, 49), fill=0, width=15)
    return drawn((46, 40), paint, invert=not restore)


def wifi_icon(level):
    def paint(d):
        for n, r in enumerate((44, 78, 112), 1):
            d.arc((100-r, 150-r, 100+r, 150+r), 225, 315,
                  fill=0 if n <= level else 195, width=19)
        d.ellipse((87, 137, 113, 163), fill=0)
        if level == 0:
            d.line((32, 28, 168, 164), fill=0, width=14)
    return drawn((50, 50), paint)


def bell_icon():
    def paint(d):
        d.ellipse([88, 8, 112, 32], fill=0)
        d.pieslice([44, 20, 156, 132], 180, 360, fill=0)
        d.polygon([(44, 76), (156, 76), (160, 130), (184, 156), (16, 156), (40, 130)], fill=0)
        d.pieslice([78, 146, 122, 190], 0, 180, fill=0)
    return drawn((50, 50), paint)


def timer_icon(hours, on):
    """A clock and a briefcase for work hours (0), or a dial with a quarter filled per hour."""
    def paint(d):
        if hours:
            d.ellipse((24, 16, 152, 144), outline=0, width=11)
            d.pieslice((40, 32, 136, 128), -90, -90 + 90 * hours, fill=0)
            font = ImageFont.truetype('LXGWWenKaiTC-Medium.ttf', 140)
            d.text((236, 80), str(hours), font=font, anchor='mm', fill=0, stroke_width=4, stroke_fill=0)
            return
        d.ellipse((12, 22, 128, 138), outline=0, width=12)
        d.line((70, 46, 70, 82, 96, 96), fill=0, width=12, joint='curve')
        d.rounded_rectangle((206, 26, 262, 70), radius=10, outline=0, width=11)
        d.rounded_rectangle((164, 48, 304, 138), radius=12, fill=0)
        d.rectangle((164, 88, 304, 95), fill=255)
        d.rectangle((222, 80, 246, 104), fill=255)
        d.rectangle((228, 86, 240, 98), fill=0)
    return drawn((80, 40), paint, invert=on)


def episode(station):
    """Address and title of the latest public episode at build time, with an offline fallback."""
    from urllib.request import Request, urlopen
    from xml.etree import ElementTree
    album = station.get('album')
    if album not in ('8125936', '8424399', '33244571'):
        return station['url'], ''
    feed = 'https://www.ximalaya.com/album/' + album + '.xml'
    try:
        with urlopen(Request(feed, headers={'User-Agent': 'KindleRadio/1.0 (Podcast)'}), timeout=8) as response:
            for _, node in ElementTree.iterparse(response):
                if node.tag != 'item':
                    continue
                enclosure = node.find('enclosure')
                link = enclosure.get('url', '') if enclosure is not None else ''
                if (link.startswith('https://jt.ximalaya.com/') and link.isascii()
                        and link.isprintable() and ' ' not in link and '.m4a?' in link):
                    return link, ' '.join((node.findtext('title') or '').split())[:160]
    except (OSError, ValueError, ElementTree.ParseError) as error:
        print('Podcast refresh failed:', album, type(error).__name__)
    return station['url'], ''


def main():
    try:
        bt.update()
    except Exception as e:
        print('forecast not refreshed:', type(e).__name__)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    lat, lon = zip(*bt.cities.values())
    # Plain HTTP: the Kindle Touch browser is too old for current TLS.
    api = ('http://api.open-meteo.com/v1/forecast?latitude=' + ','.join(map(str, lat))
           + '&longitude=' + ','.join(map(str, lon))
           + '&daily=weather_code,temperature_2m_max,temperature_2m_min'
           + '&timezone=Asia%2FTaipei&forecast_days=4')
    boot = dict(stamp=int(now.timestamp()), lunar=lunar_table(now.date()),
                places=list(bt.cities), weather=bt.weather, api=api)

    html = bt.read('kindle.html')
    # Use the Kindle's own clock; the server version corrects it from the build time.
    html = swap(html, 'diff=boot.stamp*1000-base', 'diff=0')
    html = swap(html, '<br>免越獄主畫面',
                """ <button id="wifi" class="bare" style="vertical-align:middle" onclick="put('wifi',+new Date())">Wi-Fi ?</button>""")
    start, end = html.index('function ping(k){'), html.index('function get(k,f)')
    html = html[:start] + 'function ping(k){}\n' + html[end:]
    start, end = html.index('function refresh(){'), html.index('id("battery").innerHTML')
    html = html[:start] + WEATHER_JS + html[end:]
    html = swap(html, 'setInterval(refresh,900000)', 'checkWeather();setInterval(checkWeather,300000)')
    # Kindle fonts make the page taller than the screen. Scrollbars then toggle, which
    # resizes the window and refits forever, so hide them and fit to the measured height.
    html = swap(html, 'body{margin:0;', 'html,body{height:100%;overflow:hidden}body{margin:0;')
    start, end = html.index('function fit(){'), html.index('function now(){')
    html = html[:start] + FIT_JS + FLASH_JS + html[end:]
    html = swap(html, 'fit();window.onresize=fit;', '')
    html = swap(html, "id('grid').innerHTML=s+'</table>'}", "id('grid').innerHTML=s+'</table>';fit()}")
    # Right after a view change the Kindle may still report the old size, so fit again soon.
    html = swap(html, 'window.scrollTo(0,0)}', 'fit();clearTimeout(refit);refit=setTimeout(fit,400)}')
    html = swap(html, 'setInterval(tick,10000)', 'fit();setTimeout(function(){settle();fit();flash()},2000);setInterval(flash,3600000);setInterval(tick,10000)')
    html = swap(html, '.flip{-webkit-animation:turn .45s ease-out}', CLEAR_CSS)
    stations = json.loads(bt.read('kindle_app/stations.json'))
    verified_count = len(stations)
    stations.extend(json.loads(bt.read('kindle_app/stations_pending.json')))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        for station, (url, title) in zip(stations, list(pool.map(episode, stations))):
            station.update(url=url, title=title)
    groups = list(dict.fromkeys(s['group'] for s in stations))
    js = bt.read('station_order.js') + '\n' + RADIO_JS + ALARM_JS
    for key, value in (('__VERIFIED_COUNT__', verified_count), ('__NAMES__', [s['name'] for s in stations]), ('__REGIONS__', [s['region'] for s in stations]), ('__TITLES__', [s.get('title', '') for s in stations]),
                       ('__GROUPS__', groups), ('__GROUP__', [groups.index(s['group']) for s in stations])):
        js = swap(js, key, json.dumps(value, ensure_ascii=False))
    start = html.index("var names=['")
    html = html[:start] + js + html[html.index('</script>', start):]
    html = swap(html, 'onclick="playing=!playing;radio()"', 'onclick="toggle()"')
    html = swap(html, '<span id="bars"></span>', '<span id="now"></span>')
    html = swap(html, "radio();ping('ready');", "radio();readRadio(true);setInterval(pollRadio,2000);showBell();checkBell();setInterval(checkBell,2000);")
    html = swap(html, '<span id="meter"><b id="fill"></b></span>',
                '<span id="volumeTouch"><span id="meter"><b id="fill"></b></span></span>')
    html = swap(html, '#meter{width:210px;height:16px;margin:0 10px}', """
#volumeRow button.vb{width:88px;height:52px}#volumeTouch{display:inline-block;vertical-align:middle;padding:20px 22px;touch-action:none}
#volumeTouch #meter{width:186px;height:12px;margin:0;display:block;overflow:visible}
#fill{position:relative;overflow:visible}
#fill:after{content:"";position:absolute;right:-18px;top:-13px;width:30px;height:30px;
 border:3px solid white;border-radius:50%;background:black;box-shadow:0 0 0 2px black}""")
    html = swap(html, '<div id="volumeRow">音量 <button class="bare" onclick="volume(-5)">−</button>',
                '<div id="volumeRow"><button class="on vb" onclick="volume(-5)"><img alt="小聲" width="62" height="40" id="soft"></button>')
    html = swap(html, 'class="bare" id="mute" onclick="toggleMute()">靜音',
                'class="on vb" id="mute" onclick="toggleMute()">'
                '<img id="muteOff" alt="" width="46" height="40">'
                '<img id="muteOn" alt="" width="46" height="40" style="display:none">')
    html = swap(html, '<button class="bare" onclick="volume(5)">＋</button>',
                '<button class="on vb" onclick="volume(5)"><img alt="大聲" width="62" height="40" id="loud"></button>')
    html = swap(html, '</button></div></div>\n<div id="extra">', '</button></div>\n<div id="timers">' + ''.join(
        f'<button aria-label="{label}" onclick="setTimer({i})"></button>' for i, label in enumerate(
            ('只在工作時間播放', '播放 1 小時後停止', '播放 2 小時後停止', '播放 3 小時後停止', '播放 4 小時後停止')))
        + '</div></div>\n<div id="extra">')
    html = swap(html, 'width:70%;text-align:left', 'width:44%;text-align:left')
    html = swap(html, '<td style="text-align:right"><button onclick="stations()">', '<td style="text-align:right;white-space:nowrap"><button onclick="stations()">')
    html = swap(html, '<button onclick="stations()">☰ 選台</button>',
                '<button id="bell" onclick="alarms()"></button><button id="fav" onclick="starNow()"></button><button onclick="stations()">☰ 選台</button>')
    html = swap(html, '<span id="battery"></span> 電量未知', '<span id="battery"></span> <span id="level">讀取中</span>')
    html = swap(html, 'id("battery").innerHTML=icon("battery",38);',
                BATTERY_JS + 'id("muteOff").src=icons.mute;id("muteOn").src=icons.unmute;id("soft").src=icons.softer;id("loud").src=icons.louder;press(id("soft").parentNode,function(){volume(-5)});press(id("loud").parentNode,function(){volume(5)});press(id("mute"),toggleMute);id("battery").innerHTML=icon("battery",24);readBattery();setInterval(readBattery,60000);')
    # Larger calendar (as in the v.0.1.10 layout), paid for with a smaller clock.
    html = swap(html, '#grid td{height:30px;font-size:23px}', '#grid td{height:38px;font-size:27px}')
    html = swap(html, '#grid th{font-size:17px;height:26px}', '#grid th{font-size:20px;height:28px}')
    html = swap(html, '#grid span{display:inline-block;width:30px;line-height:30px;',
                '#grid span{display:inline-block;width:36px;line-height:36px;')
    html = swap(html, 'font:bold 102px Arial;letter-spacing:-3px', 'font:bold 78px Arial;letter-spacing:-2px')
    html = swap(html, '<td style="width:66%" onclick="toggleFull()">',
                '<td style="width:57%" onclick="toggleFull()">')
    html = swap(html, '#clock{padding:10px 0;', '#clock{padding:5px 0;')
    html = swap(html, '#clock #date{font-size:21px;', '#clock #date{font-size:28px;')
    html = swap(html, '#clock #date b{display:block;font-size:42px;', '#clock #date b{display:block;font-size:48px;')
    html = swap(html, 'v.0.2.0', 'v.0.5.11')
    html = swap(html, 'function readBattery(){', """
function wifiStatus(n,t,asleep){
 if(Math.abs(+new Date()/1000-t)>120)n=-1,asleep=0;
 wifiAsleep=!!asleep;
 var s=icon('wifi'+(n<0?0:n),24)+' Wi-Fi'+(asleep?' 休眠':n<0?' ?':'');
 if(id('wifi')._shown!==s)id('wifi').innerHTML=id('wifi')._shown=s;
 if(n>0)checkWeather();
}
function readWifi(){
 var s=document.createElement('script');
 s.src='wifi.js?'+(+new Date());
 s.onload=function(){if(s.parentNode)s.parentNode.removeChild(s)};
 s.onerror=function(){wifiStatus(-1,0);s.onload()};
 document.body.appendChild(s)
}
readWifi();setInterval(readWifi,30000);
function readBattery(){""")
    html = swap(html, '__BOOT__', json.dumps(boot, ensure_ascii=False))
    html = swap(html, '__ICONS__', json.dumps(dict(json.loads(bt.icons), logo=bold_logo(), bell=bell_icon(),
                                                     mute=mute_icon(False), unmute=mute_icon(True),
                                                     softer=speaker_icon(1, False), louder=speaker_icon(3, True),
                                                     **{'wifi'+str(i): wifi_icon(i) for i in range(4)},
                                                     **{f'timer{i}{on}': timer_icon(i, on)
                                                        for i in range(5) for on in ('', 'on')})))

    app = OUT / 'meishan'
    app.mkdir(parents=True, exist_ok=True)
    (app / 'index.html').write_text(html, encoding='utf8', newline='\n')
    shutil.copyfile('kindle_app/config.xml', app / 'config.xml')
    for name, target in (('radio.sh', app), ('battery.sh', app), ('restart_watch.sh', app), ('emergency.sh', OUT)):
        script = Path('kindle_app', name).read_text(encoding='utf8')
        (target / name).write_text(script, encoding='utf8', newline='\n')
    # One address per line, in the same order as the names on the page.
    (app / 'stations.txt').write_text(''.join(s['url'] + '\n' for s in stations), encoding='ascii', newline='\n')
    shutil.copyfile('ClockTest.mp3', app / 'test.mp3')
    for name in ('birds', 'insects', 'birds-short', 'insects-short'):
        shutil.copyfile(f'kindle_app/{name}.mp3', app / f'{name}.mp3')
    shutil.copyfile('kindle_app/radio-stream', app / 'radio-stream')
    print('built', app / 'index.html', (app / 'index.html').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
