const heading=header.querySelector('strong')
const fonts={'zh-TW':'ClockKai,DFKai-SB,serif',ja:'"Yu Mincho","MS Mincho",serif',ko:'"Malgun Gothic",sans-serif',en:'Georgia,serif'}
const original={lang:'zh-TW',text:'大南五甲邦基師'}
const titleKey='kindle-heading'
function readHeading(){return JSON.parse(localStorage.getItem(titleKey)||'null')||original}
function paintTitle(node,{lang,text,face}){
 node.lang=lang
 node.textContent=text
 const hei=lang==='zh-TW'&&face==='hei'
 node.style.color='#000'
 node.style.fontFamily=hei?'"Microsoft JhengHei","微軟正黑體",sans-serif':fonts[lang]
 node.style.fontWeight=(lang==='zh-TW'&&!hei)?'400':'700'
 node.style.fontSize=(lang==='zh-TW')?'24px':'21px'
 for(let n=20;n>=10&&node.scrollWidth>node.clientWidth;n--)node.style.fontSize=n+'px'
}
function applyHeading(){
 const data=readHeading()
 paintTitle(heading,data)
 document.title=data.text+' · Kindle Touch 預覽'
}
main.insertAdjacentHTML('beforeend','<dialog id="headingSettings" aria-label="抬頭設定"><form><section><strong>抬頭設定</strong><button type="button" id="cancelTitle">取消 ×</button></section><label>抬頭語系<select id="headingLocale"><option value="zh-TW">繁體中文</option><option value="ja">日本語（日文）</option><option value="ko">한국어（韓文）</option><option value="en">English（英文）</option></select></label><label id="faceRow">中文字型<select id="face"><option value="kai">楷書</option><option value="hei">微軟正黑體</option></select></label><label>抬頭文字<input id="headingText" required maxlength="24" autocomplete="off"></label><small>語系只切換抬頭字型，文字請自行輸入。</small><div class="sample"><strong id="headingSample"></strong></div><section><button type="button" id="resetTitle">載入預設</button><button class="black" type="submit">儲存設定</button></section></form></dialog>')
const settings=$('headingSettings'),field=$('headingText'),locale=$('headingLocale')
function previewTitle(){
 $('faceRow').hidden=locale.value!=='zh-TW'
 const text=field.value.trim()
 paintTitle($('headingSample'),{lang:locale.value,face:$('face').value,text})
 field.setCustomValidity(!text?'請輸入抬頭文字':$('headingSample').scrollWidth>178?'文字過長，請縮短抬頭':'')
}
function fillHeading(data){field.value=data.text;locale.value=data.lang;$('face').value=data.face||'kai';previewTitle()}
function editHeading(){settings.show();fillHeading(readHeading());field.focus()}
heading.setAttribute('role','button')
heading.tabIndex=0
heading.title='修改抬頭與語系'
heading.onclick=e=>{e.stopPropagation();editHeading()}
heading.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();editHeading()}}
$('cancelTitle').onclick=()=>settings.close()
$('resetTitle').onclick=()=>fillHeading(original)
settings.oninput=previewTitle
settings.querySelector('form').onsubmit=e=>{
 e.preventDefault()
 localStorage.setItem(titleKey,JSON.stringify({lang:locale.value,face:$('face').value,text:field.value.trim()}))
 settings.close()
 applyHeading()
}
addEventListener('storage',e=>{if(e.key===titleKey)applyHeading()})
applyHeading()
