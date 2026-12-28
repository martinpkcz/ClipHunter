// Test the editor state transitions without downloading a browser or using TCP.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('web/index.html','utf8');
class Element {
  constructor(){
    Object.assign(this,{children:[],style:{},classList:{add(){},remove(){},toggle(){}},
      currentTime:0,paused:true,readyState:2,clientWidth:550,clientHeight:410,value:''});
  }
  append(...items){this.children.push(...items)}
  replaceChildren(){this.children=[]}
  setAttribute(){} removeAttribute(){} addEventListener(){} scrollIntoView(){}
  pause(){this.paused=true}
  showModal(){this.open=true}
  close(){this.open=false}
  reportValidity(){return true}
  getContext(){return {drawImage(){},clearRect(){},fillRect(){}}}
}
const els=Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
for(const [id,value] of Object.entries({ratio:'vertical',mode:'crop',quality:1080,style:'white',x:.5,y:.5,model:'base',subs:'none'}))els[id].value=value;
let job,request;
const context={
  document:{querySelector:()=>new Element(),querySelectorAll:()=>[],getElementById:id=>els[id],createElement:()=>new Element()},
  window:{scrollTo(){}},ResizeObserver:class{observe(){}},File:class{},setTimeout,confirm:()=>true,
  fetch:async(key,opt)=>{
    if(opt.method==='POST'){job=key;request=JSON.parse(opt.body)}
    const result={
      demo:{width:960,height:540,duration:24,audio:true},
      analyze:{clips:[{start:1,end:8,reason:'Peak'},{start:12,end:19,reason:'Action'}],wave:[.8,.4],srt:request?.srt},
      render:{folder:'abc',files:[{name:'ClipHunter-01',subs:true}]}
    }[job];
    return {ok:true,headers:{get:()=>'application/json'},json:async()=>key==='caps'?{face:false,whisper:false}:{state:'done',result}};
  }
};
vm.createContext(context);
vm.runInContext(fs.readFileSync('web/app.js','utf8'),context);
(async()=>{
  await els.demo.onclick();
  assert.equal(els.error.open,undefined,els.err.textContent);
  assert.equal(els.clips.children.length,2);
  assert.equal(els.start.value,1);
  assert.equal(els.subtitle.textContent,'PŘIPRAV SE');
  els.start.value='2.25';els.start.onchange();
  els.ratio.value='square';els.ratio.oninput();
  els.clips.children[1].children[1].onclick();
  assert.equal(els.ratio.value,'vertical');
  els.clips.children[1].children[2].onclick();
  assert.equal(els.start.value,2.25);
  await els.render.onclick();
  assert.equal(els.error.open,undefined,els.err.textContent);
  assert.equal(request.clips.length,1);
  assert.equal(request.clips[0].ratio,'square');
  assert.equal(els.zip.href,'download/abc/ClipHunter.zip');
  console.log('Editor state OK');
})().catch(err=>{console.error(err);process.exitCode=1});
