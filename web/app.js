'use strict';
const $=id=>document.getElementById(id);
const video=$('video'), wave=$('wave'), stage=document.querySelector('.stage');
const icons={
  play:'M6 4L20 12 6 20Z',pause:'M6 4H10V20H6ZM14 4H18V20H14Z',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4.5 2.6Q12 12 12 14M12 17v.1',
  lock:'M5 10H19V21H5ZM8 10V7a4 4 0 1 1 8 0v3M12 15v2',
  upload:'M12 16V3M7 8l5-5 5 5M4 15v5h16v-5',
  download:'M12 3v13M7 11l5 5 5-5M4 15v5h16v-5',
  arrow:'M4 12h16M14 6l6 6-6 6',plus:'M4 12h16M12 4v16',
  reset:'M4 10a8 8 0 1 1 1 7M4 4v6h6',
  sliders:'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0',
  volume:'M3 9h4l5-4v14l-5-4H3ZM16 9q3 3 0 6M19 6q6 6 0 12',
  mute:'M3 9h4l5-4v14l-5-4H3ZM16 9l6 6M16 15l6-6',
  scan:'M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M3 12h18'
};
function icon(name){
  return '<svg viewBox="0 0 24 24" aria-hidden="true" fill="'+(['play','pause'].includes(name)?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[name]+'"/></svg>';
}
document.querySelectorAll('[data-icon]').forEach(n=>n.innerHTML=icon(n.dataset.icon));
for(let i=0;i<99;i++){
  const bar=document.createElement('i');
  bar.style.height=12+Math.abs(Math.sin(i*.22)*Math.cos(i*1.41))*72+'%';
  if(i>=28&&i<=68)bar.className='on';
  $('deco').append(bar);
}
let meta=null,clips=[],current=-1,signal=[],cues=[],url='',caps={},rangePlay=false,uploading=null;
const active=()=>clips[current];
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b));
const two=v=>String(v).padStart(2,'0');
function time(t){
  t=Math.max(0,Math.floor(t));
  return (t>=3600?Math.floor(t/3600)+':':'')+two(Math.floor(t/60)%60)+':'+two(t%60);
}
function fail(err){
  if(err.name==='AbortError')return;
  $('err').textContent=err.message||String(err);
  $('error').showModal();
}
function click(id,fn){$(id).onclick=()=>Promise.resolve().then(fn).catch(fail)}
async function api(key,data,abort){
  const res=await fetch(key,data===undefined?{}:{method:'POST',headers:{'X-ClipHunter':'1'},
    body:['demo','clear','cancel'].includes(key)?null:(data instanceof File?data:JSON.stringify(data)),signal:abort});
  if(!res.headers.get('Content-Type')?.includes('application/json'))throw Error('Spusť aplikaci znovu z terminálu.');
  const result=await res.json();
  if(!res.ok)throw Error(result.error||'Chyba místní aplikace.');
  return result;
}
async function job(action,data={}){
  video.pause();
  $('busy').showModal();
  $('cancel').disabled=false;
  $('message').textContent=action==='upload'?'Připravuji místní kopii videa…':'Příprava…';
  $('percent').textContent='';
  $('progress').removeAttribute('value');
  try{
    if(action==='upload')uploading=new AbortController();
    await api(action,data,uploading?.signal);
    uploading=null;
    for(;;){
      const status=await api('status');
      if(status.state==='done')return status.result;
      if(status.state==='error')throw Error(status.message);
      if(status.state==='cancelled')throw new DOMException('Zrušeno','AbortError');
      $('message').textContent=status.message;
      $('progress').value=status.progress;
      $('percent').textContent=status.progress+' %';
      await new Promise(resolve=>setTimeout(resolve,300));
    }
  }finally{uploading=null;$('busy').close()}
}
$('busy').oncancel=e=>e.preventDefault();
click('cancel',async()=>{
  $('cancel').disabled=true;
  if(uploading)uploading.abort();else await api('cancel',{});
});
document.querySelectorAll('[data-close]').forEach(n=>n.onclick=()=>n.closest('dialog').close());
$('view').onclose=()=>$('result').pause();
click('help',()=>$('guide').showModal());
api('caps').then(c=>{
  caps=c;
  if(!c.face){$('face').disabled=true;$('face').textContent='Obličej • chybí OpenCV'}
  if(!c.whisper){$('whisperOpt').disabled=true;$('whisperOpt').textContent='Whisper • nenainstalováno'}
  $('features').textContent='Whisper '+(c.whisper?'je dostupný':'není nainstalovaný')+'. Sledování obličeje '+(c.face?'je dostupné.':'není nainstalované.');
}).catch(fail);

function parseCaptions(){
  cues=[];
  if($('subs').value==='srt'){
    for(const block of $('srt').value.replace(/\r/g,'').split(/\n[ \t]*\n/)){
      const match=block.match(/(\d{1,3}:\d\d:\d\d[.,]\d+)\s*-->\s*(\d{1,3}:\d\d:\d\d[.,]\d+)\s*\n([\s\S]*)/);
      const sec=s=>s.replace(',','.').split(':').reduce((n,x)=>n*60+Number(x),0);
      if(match)cues.push([sec(match[1]),sec(match[2]),match[3].replace(/<[^>]*>/g,'').trim()]);
    }
  }
  caption();
}
function caption(){
  const sub=$('subtitle');
  const text=$('style').value==='off'?'':cues.find(c=>c[0]<=video.currentTime&&c[1]>video.currentTime)?.[2]||'';
  if(sub.textContent!==text){
    sub.textContent=text;
    sub.classList.remove('pop');
    void sub.offsetWidth;
    sub.classList.add('pop');
  }
  sub.style.color=$('style').value==='gold'?'#fff200':'white';
}
function subtitleMode(){
  $('import').hidden=$('subs').value!=='srt';
  $('whisper').hidden=$('subs').value!=='whisper';
  parseCaptions();
}
$('subs').onchange=subtitleMode;
$('srt').oninput=parseCaptions;
click('openSrt',()=>$('srtFile').click());
$('srtFile').onchange=async e=>{
  if(!e.target.files[0])return;
  $('srt').value=await e.target.files[0].text();
  e.target.value='';parseCaptions();
};
click('defaults',()=>{
  $('length').value=30;$('count').value=3;$('subs').value='none';
  $('lang').value='';$('model').value='base';subtitleMode();
});
const demoSrt='1\n00:00:00,350 --> 00:00:03,000\nPŘIPRAV SE\n\n2\n00:00:03,050 --> 00:00:05,000\nTEĎ!\n\n3\n00:00:08,000 --> 00:00:10,900\nDRUHÉ KOLO\n\n4\n00:00:11,100 --> 00:00:12,950\nRYCHLEJI!\n\n5\n00:00:16,000 --> 00:00:18,900\nPOSLEDNÍ BRÁNA\n\n6\n00:00:19,000 --> 00:00:21,600\nHOTOVO!';
async function openSource(file){
  if(file&&$('subs').value==='srt'&&!$('srt').value.trim()){
    $('import').scrollIntoView();throw Error('Nejdřív otevři soubor SRT nebo zvol možnost Bez titulků.');
  }
  if(!file){
    $('length').value=7;$('count').value=3;$('srt').value=demoSrt;$('subs').value='srt';subtitleMode();
  }
  meta=await job(file?'upload':'demo',file||{});
  url=file?URL.createObjectURL(file):'drive.mp4';
  $('home').hidden=true;$('studio').hidden=false;$('findArea').hidden=false;
  $('filename').textContent=file?file.name:'Neon Drive · Ukázka';
  $('meta').textContent=meta.width+' × '+meta.height+'  ·  '+time(meta.duration)+'  ·  '+(meta.audio?'Se zvukem':'Bez zvuku');
  $('hint').textContent='Nové hledání nahradí předchozí návrhy a jejich úpravy.';
  $('proxy').hidden=true;
  video.src=url;
  display();drawList();format();
  await hunt();
}
click('choose',()=>$('file').click());
$('file').onchange=e=>{if(e.target.files[0])openSource(e.target.files[0]).catch(fail);e.target.value=''};
click('demo',()=>openSource(null));
for(const event of ['dragenter','dragover','dragleave','drop']){
  $('drop').addEventListener(event,e=>{
    e.preventDefault();$('drop').classList.toggle('active',event.startsWith('drag')&&event!=='dragleave');
    if(event==='drop'&&e.dataTransfer.files[0])openSource(e.dataTransfer.files[0]).catch(fail);
  });
}
click('reset',async()=>{
  if(clips.length&&!confirm('Otevřít nové video? Neuložené klipy a úpravy se smažou.'))return;
  video.pause();video.removeAttribute('src');video.load();
  $('result').removeAttribute('src');$('result').load();
  await api('clear',{});
  if(url.startsWith('blob:'))URL.revokeObjectURL(url);
  location.reload();
});
video.onerror=()=>{$('proxy').hidden=false};
click('proxy',async()=>{
  await job('proxy');
  $('proxy').hidden=true;video.src='preview.mp4';
});
async function hunt(){
  if(!$('length').reportValidity()||!$('length').value)throw Error('Délka musí být 1 až 180 sekund.');
  const mode=$('subs').value;
  if(mode==='srt'&&!$('srt').value.trim())throw Error('Doplň titulky do pole SRT nebo vyber možnost Bez titulků.');
  const result=await job('analyze',{length:+$('length').value,count:+$('count').value,
    whisper:mode==='whisper',srt:mode==='srt'?$('srt').value:'',lang:$('lang').value,model:$('model').value});
  if(mode==='whisper'){
    $('srt').value=result.srt;$('subs').value='srt';subtitleMode();
    if(!result.srt)$('hint').textContent='Whisper nenašel žádnou řeč.';
  }
  signal=result.wave;
  clips=result.clips.map(c=>({...c,...options(),checked:true}));
  select(0);window.scrollTo(0,0);
}
click('find',()=>{if(!clips.length||confirm('Nahradit předchozí návrhy a úpravy?'))return hunt()});
function options(){
  return {ratio:$('ratio').value,mode:$('mode').value,x:+$('x').value,y:+$('y').value,
    quality:+$('quality').value,style:$('style').value};
}
function select(index){
  current=index;
  video.pause();rangePlay=false;
  const c=active();
  for(const key of Object.keys(options()))$(key).value=c[key];
  $('start').value=c.start;$('end').value=c.end;
  if(video.readyState)video.currentTime=c.start;
  drawList();format();display();
}
function updateCount(){
  const selected=clips.filter(c=>c.checked);
  $('amount').textContent=clips.length||'';
  $('all').hidden=!clips.length;
  $('all').textContent=selected.length===clips.length?'Zrušit vše':'Vybrat vše';
  $('render').disabled=!selected.length;
  $('summary').textContent='Vybráno '+selected.length+' z '+clips.length+'  ·  '+time(selected.reduce((n,c)=>n+c.end-c.start,0))+' celkem';
}
function drawList(){
  $('clips').replaceChildren();$('noClips').hidden=!!clips.length;$('trim').hidden=!clips.length;
  $('add').disabled=clips.length>=12;
  clips.forEach((c,i)=>{
    const row=document.createElement('div');
    row.className='clip'+(current===i?' active':'');
    const box=document.createElement('input');
    box.type='checkbox';box.checked=c.checked;box.setAttribute('aria-label','Exportovat klip '+(i+1));
    box.onchange=()=>{c.checked=box.checked;updateCount()};
    const title=document.createElement('button');
    title.textContent=two(i+1)+' · '+c.reason;
    const sub=document.createElement('small');sub.textContent=time(c.start)+' – '+time(c.end);
    title.append(sub);title.onclick=()=>select(i);
    const remove=document.createElement('button');
    remove.className='ghost remove';remove.textContent='×';remove.title='Odebrat klip';
    remove.setAttribute('aria-label','Odebrat klip '+(i+1));
    remove.onclick=()=>{
      clips.splice(i,1);
      if(clips.length)select(Math.min(current-(i<current?1:0),clips.length-1));
      else{current=-1;video.pause();drawList();display()}
    };
    row.append(box,title,remove);$('clips').append(row);
  });
  updateCount();
}
click('all',()=>{
  const val=!clips.every(c=>c.checked);clips.forEach(c=>c.checked=val);drawList();
});
click('add',()=>{
  const len=Math.min(meta.duration,clamp(+$('length').value,1,180));
  const start=Math.min(video.currentTime,meta.duration-len);
  clips.push({...options(),start:+start.toFixed(3),end:+(start+len).toFixed(3),reason:'Vlastní úsek',checked:true});
  select(clips.length-1);$('clips').scrollTop=$('clips').scrollHeight;
});
click('apply',()=>{clips.forEach(c=>Object.assign(c,options()));$('apply').textContent='Použito ✓';setTimeout(()=>$('apply').textContent='Použít pro všechny klipy',1400)});
function trim(which,value){
  const c=active();if(!c)return;
  if(which==='start')c.start=clamp(value,Math.max(0,c.end-180),c.end-.25);
  else c.end=clamp(value,c.start+.25,Math.min(meta.duration,c.start+180));
  $(which).value=+c[which].toFixed(3);
  video.pause();video.currentTime=c[which];drawList();display();
}
for(const key of ['start','end'])$(key).onchange=()=>trim(key,+$(key).value);
click('fromHere',()=>trim('start',video.currentTime));click('toHere',()=>trim('end',video.currentTime));
function format(){
  if(!meta)return;
  const opts=options(),ratio={vertical:9/16,square:1,wide:16/9}[opts.ratio],src=meta.width/meta.height;
  if(active())Object.assign(active(),opts);
  const height=Math.min(stage.clientWidth/ratio,stage.clientHeight);
  $('screen').style.height=height+'px';$('screen').style.width=height*ratio+'px';
  const fit=opts.mode==='fit';
  $('faceNote').hidden=opts.mode!=='face';
  $('position').hidden=fit;
  $('xLabel').hidden=src<=ratio+.001;$('yLabel').hidden=src>=ratio-.001;
  video.style.objectFit=fit?'contain':'cover';
  const pos=(val,f)=>f>=1?50:100*clamp((val-f/2)/(1-f),0,1);
  video.style.objectPosition=fit?'50% 50%':pos(opts.x,ratio/src)+'% '+pos(opts.y,src/ratio)+'%';
  $('back').hidden=!fit;
  $('subtitle').style.fontSize=7*Math.min(1,1/ratio)+'cqw';
  background();caption();
}
function background(){
  if(!$('back').hidden&&video.readyState>=2){
    const c=$('back');c.width=300;c.height=300*meta.height/meta.width;
    c.getContext('2d').drawImage(video,0,0,c.width,c.height);
  }
}
new ResizeObserver(format).observe(stage);
for(const key of Object.keys(options()))$(key).oninput=format;
function display(){
  if(!meta)return;
  const t=video.currentTime,d=meta.duration,w=wave.width,h=wave.height,g=wave.getContext('2d');
  $('clock').textContent=time(t)+' / '+time(d);
  g.clearRect(0,0,w,h);
  const c=active();
  if(c){g.fillStyle='#baf76823';g.fillRect(w*c.start/d,0,w*(c.end-c.start)/d,h)}
  const step=Math.max(1,Math.floor(signal.length/160));
  for(let i=0;i<signal.length;i+=step){
    const x=i/signal.length,amp=Math.max(.06,signal[i]);
    g.fillStyle=c&&x*d>=c.start&&x*d<=c.end?'#bbf86a':'#777883';
    g.fillRect(x*w,(1-amp)*h/2,Math.max(1,Math.min(6,w*step/signal.length-2)),amp*h);
  }
  g.fillStyle='white';g.fillRect(t/d*w,0,3,h);background();caption();
}
wave.onpointerdown=e=>{
  const r=wave.getBoundingClientRect();video.pause();rangePlay=false;
  video.currentTime=meta.duration*clamp((e.clientX-r.left)/r.width,0,1);
};
function toggle(){
  if(!video.paused){video.pause();return}
  const c=active();
  if(c&&(video.currentTime<c.start-.01||video.currentTime>=c.end-.04))video.currentTime=c.start;
  rangePlay=!!c;video.play().catch(fail);
}
click('play',toggle);video.onclick=toggle;
video.onloadedmetadata=()=>{if(active())video.currentTime=active().start;format()};
video.onseeked=display;video.ontimeupdate=display;
video.onpause=()=>{$('play').innerHTML=icon('play')};
function frame(){
  if(video.paused)return;
  if(rangePlay&&active()&&video.currentTime>=active().end){video.pause();video.currentTime=active().end}
  display();requestAnimationFrame(frame);
}
video.onplay=()=>{$('play').innerHTML=icon('pause');requestAnimationFrame(frame)};
click('sound',()=>{video.muted=!video.muted;$('sound').innerHTML=icon(video.muted?'mute':'volume')});
document.onkeydown=e=>{
  if(!meta||document.querySelector('dialog[open]')||e.target.matches('input,textarea,select'))return;
  if(e.code==='Space'&&e.target.matches('button,a'))return;
  if(e.code==='Space'){e.preventDefault();toggle()}
  if(e.key==='[')trim('start',video.currentTime);
  if(e.key===']')trim('end',video.currentTime);
};
click('render',async()=>{
  if($('subs').value==='whisper')throw Error('Pro automatický přepis nejprve spusť hledání klipů s Whisperem.');
  const selected=clips.filter(c=>c.checked);
  const out=await job('render',{clips:selected,srt:$('subs').value==='srt'?$('srt').value:''});
  $('exports').hidden=false;
  $('files').replaceChildren();
  const base='download/'+out.folder+'/';
  $('zip').href=base+'ClipHunter.zip';
  for(const item of out.files){
    const row=document.createElement('div');row.className='file';
    const title=document.createElement('strong');title.textContent=item.name;row.append(title);
    if(item.fallback){
      const msg=document.createElement('small');msg.textContent='Obličej nenalezen. Použit výchozí výřez.';row.append(msg);
    }
    const play=document.createElement('button');play.textContent='Přehrát';
    play.onclick=()=>{$('result').src='watch/'+out.folder+'/'+item.name+'.mp4';$('view').showModal();$('result').play().catch(fail)};
    row.append(play);
    for(const ext of item.subs?['mp4','srt']:['mp4']){
      const a=document.createElement('a');a.textContent=ext.toUpperCase();a.href=base+item.name+'.'+ext;
      a.className='btn';a.download='';row.append(a);
    }
    $('files').append(row);
  }
  $('exports').scrollIntoView({behavior:'smooth',block:'center'});
});
