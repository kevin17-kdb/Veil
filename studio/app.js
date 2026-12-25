'use strict';
const $=id=>document.getElementById(id), W=1280,H=720;
const screenEl=$('screen'), view=screenEl.getContext('2d'),video=document.querySelector('video');
function surface(){
  const c=document.createElement('canvas'); c.width=W;c.height=H;
  return c.getContext('2d',{willReadFrequently:true});
}
const input=surface(),filtered=surface(),sample=surface();
const bytes=ctx=>ctx.getImageData(0,0,W,H).data;
const notice=msg=>$('notice').textContent=msg;
let session={},stream=null,mode='sample',editing=false,manual=[],draft=[],start=null,drag=null,
  generation=0,busy=null,output=null,camera='',sending=false,checking=false,
  snapshot=null,regions=[],frames=0,last=performance.now(),sourceSize='',ocrFailed=false;
function makeSample(){
  const g=sample;
  function text(str,x,y,size=24,color='#27374d',weight=500){
    g.fillStyle=color;g.font=weight+' '+size+'px Arial';g.fillText(str,x,y);
  }
  g.fillStyle='#eef2f8';g.fillRect(0,0,W,H);
  g.fillStyle='#182f48';g.fillRect(0,0,W,95);
  g.fillStyle='#91efbe';g.fillRect(44,30,34,34);
  text('ECE     /     Student portal',98,57,26,'white',600);
  text('faculty@example.edu',936,57,25,'#eef5ff');
  text('Digital systems lab',48,171,43,'#152842',700);
  text('Section B    /    Semester 5    /    Sample records',50,212,22,'#536a86');
  g.fillStyle='white';g.fillRect(45,252,1190,400);
  const xs=[76,240,540,914,1070];
  ['BENCH','ROLL NO.','EXPERIMENT','MARKS','STATUS'].forEach((v,i)=>text(v,xs[i],297,18,'#536a86',600));
  ['UART transmitter','FIFO controller','PWM generator','Booth multiplier','Priority encoder'].forEach((v,i)=>{
    const y=361+i*65;
    g.fillStyle='#e7edf4';g.fillRect(70,y-40,1135,2);
    ['B0'+(i+1),'EC-2026-0'+(18+7*i),v,[23,21,24,22,19][i]+' / 25','Submitted'].forEach((s,j)=>
      text(s,xs[j],y,23,j===4?'#087552':'#27374d'));
  });
  text('Fictional data for demonstration',46,694,18,'#536a86');
}
function combined(auto){
  const all=manual.map(b=>b.slice());
  for(const [x,y,r,d] of auto){
    const match=all.find(([l,t,w,h])=>x<w && r>l && y<h && d>t);
    if(match){
      match[0]=Math.min(match[0],x);match[1]=Math.min(match[1],y);
      match[2]=Math.max(match[2],r);match[3]=Math.max(match[3],d);
    }else all.push([x,y,r,d]);
  }
  // Never silently discard a detected region.
  return all.length>4 ? [[0,0,W,H]] : all;
}
function area(boxes){
  const edges=[...new Set(boxes.flatMap(b=>[b[0],b[2]]))].sort((a,b)=>a-b);
  let sum=0;
  for(let i=1;i<edges.length;i++){
    let bottom=0;
    for(const [,y,,b] of boxes.filter(([x,,r])=>x<=edges[i-1]&&r>=edges[i]).sort((a,b)=>a[1]-b[1])){
      sum+=(edges[i]-edges[i-1])*Math.max(0,b-Math.max(bottom,y));bottom=Math.max(b,bottom);
    }
  }
  return sum;
}
function showList(){
  const boxes=editing?draft:regions;
  $('total').textContent=boxes.length+' / 4';
  $('list').replaceChildren();
  if(!boxes.length)$('list').textContent='No zones · Output black';
  boxes.forEach((b,i)=>{
    const row=document.createElement('div');row.className='zone';
    const [x,y,r,d]=b;
    const label=b[2]-x===W && b[3]-y===H?'Full':i<manual.length||editing?'Manual':'OCR';
    row.innerHTML='<b>0'+(i+1)+'</b><span>'+x+', '+y+' · '+(r-x)+'×'+(d-y)+'</span>';
    const action=document.createElement(editing?'button':'small');
    action.textContent=editing?'×':label;
    if(editing){action.setAttribute('aria-label','Remove mask '+(i+1));action.onclick=()=>{draft.splice(i,1);drawEdit();};}
    row.append(action);$('list').append(row);
  });
}
async function post(path,data,headers={}){
  const response=await fetch('/'+path,{method:'POST',body:data,headers:{'X-Veil':session.key,...headers},
    signal:AbortSignal.timeout(path==='ocr'?45000:18000)});
  if(!response.ok)throw Error(path);
  return response;
}
function toOutput(){
  if(output&&!output.closed){
    let canvas;
    try{canvas=output.document.querySelector('canvas');}
    catch{output=null;$('output').textContent='Open output window ↗';return;}
    if(canvas)canvas.getContext('2d').drawImage(filtered.canvas,0,0);
  }
}
function cameraFrame(){
  if(!camera||sending)return;
  const id=camera,stamp=generation;
  sending=true;
  post('video',bytes(filtered),{'X-Camera':id}).catch(()=>{
    if(camera===id){stopCamera();notice('Camera disconnected. Check the driver and restart the camera.');}
  }).finally(()=>{sending=false;if(stamp!==generation)cameraFrame();});
}
function stopCamera(){
  const id=camera;camera='';$('camera').textContent='Start virtual camera';
  if(id)post('stop',null,{'X-Camera':id}).catch(()=>{});
}
function blank(status){
  generation++;snapshot=null;lastRaw=null;regions=[];frames=0;last=performance.now();
  filtered.fillStyle='black';filtered.fillRect(0,0,W,H);
  view.drawImage(filtered.canvas,0,0);toOutput();cameraFrame();
  $('status').textContent=status;$('area').textContent='100%';
  $('time').textContent=$('rate').textContent='—';
  $('verify').disabled=$('export').disabled=true;
  showList();
}
function drawSource(){
  if(mode==='sample'){input.drawImage(sample.canvas,0,0);return;}
  if(!stream||video.readyState<2||!video.videoWidth)throw Error('No video');
  const w=video.videoWidth,h=video.videoHeight;
  const size=w+'x'+h;
  if(sourceSize && sourceSize!==size)throw Error('Size changed');
  sourceSize=size;
  const s=Math.min(W/w,H/h);
  input.fillStyle='black';input.fillRect(0,0,W,H);
  input.drawImage(video,(W-w*s)/2,(H-h*s)/2,w*s,h*s);
}
function drawEdit(){
  view.drawImage(input.canvas,0,0);
  [...draft,...(drag?[drag]:[])].forEach(([l,t,r,b],i)=>{
    view.fillStyle='rgba(18,67,62,.65)';view.fillRect(l,t,r-l,b-t);
    view.strokeStyle='#59ffba';view.lineWidth=3;view.strokeRect(l,t,r-l,b-t);
    view.fillStyle='#acffcf';view.font='bold 22px Arial';view.fillText('0'+(i+1),l+7,t+25);
  });
  showList();
}
function editState(value){
  editing=value;drag=start=null;
  screenEl.classList.toggle('edit',editing);
  $('edit').textContent=editing?'Apply masks':'Edit zones';
  $('editing').hidden=!editing;$('ocr').disabled=!session.key||editing;
  $('hint').textContent=editing?'Private editor · Drag rectangles on the original':'Output preview';
}
function beginEdit(){
  draft=manual.slice();editState(true);blank('Editing · Output black');
  try{drawSource();drawEdit();notice('Drag to cover private content. Only the editor shows the original. Apply masks when ready.');}
  catch{stop();notice('Capture unavailable or resized. Select the source again.');}
}
function finishEdit(save){
  if(save)manual=draft.slice();
  editState(false);blank('Preparing');ocrFailed=false;
  notice('Fixed masks stay in place when you scroll. Check the output before sharing.');
}
$('edit').onclick=()=>editing?finishEdit(true):beginEdit();
$('clear').onclick=()=>{draft=[];drawEdit();};
$('cancel').onclick=()=>finishEdit(false);
function point(e){
  const r=screenEl.getBoundingClientRect();
  return [Math.max(0,Math.min(W,Math.round((e.clientX-r.left)*W/r.width))),
          Math.max(0,Math.min(H,Math.round((e.clientY-r.top)*H/r.height)))];
}
screenEl.onpointerdown=e=>{
  if(!editing||!e.isPrimary)return;
  if(draft.length>=4){notice('Four masks selected. Remove one before drawing another.');return;}
  screenEl.setPointerCapture(e.pointerId);start=point(e);
};
screenEl.onpointermove=e=>{
  if(!start||!e.isPrimary)return;
  const [x,y]=point(e),[a,b]=start;
  drag=[Math.min(x,a),Math.min(y,b),Math.max(x,a),Math.max(y,b)];drawEdit();
};
screenEl.onpointerup=e=>{
  if(!start||!e.isPrimary)return;
  screenEl.onpointermove(e);
  if(drag&&drag[0]<drag[2]&&drag[1]<drag[3])draft.push(drag);
  start=drag=null;drawEdit();
};
screenEl.onpointercancel=()=>{start=drag=null;if(editing)drawEdit();};
async function processFrame(){
  if(busy===generation||editing||mode==='off'||ocrFailed)return;
  busy=generation;
  const stamp=generation,now=performance.now();
  try{
    drawSource();
    const automatic=$('ocr').checked;
    let auto=[];
    if(automatic){
      const response=await post('ocr',bytes(input));
      auto=await response.json();
      if(stamp!==generation)return;
      if(!Array.isArray(auto)||!auto.every(b=>Array.isArray(b)&&b.length===4&&b.every(Number.isInteger)&&
        b[0]>=0&&b[1]>=0&&b[2]<=W&&b[3]<=H&&b[0]<b[2]&&b[1]<b[3]))throw Error('OCR');
    }
    const boxes=combined(auto);
    const changed=JSON.stringify(boxes)!==JSON.stringify(regions);
    regions=boxes;
    filtered.fillStyle='black';
    if(boxes.length){
      filtered.drawImage(input.canvas,0,0);
      for(const [x,y,r,b] of boxes)filtered.fillRect(x,y,r-x,b-y);
    }else filtered.fillRect(0,0,W,H);
    view.drawImage(filtered.canvas,0,0);toOutput();cameraFrame();
    snapshot=true;lastRaw=session.rtl?bytes(input):null;
    if(changed)showList();
    $('status').textContent=manual.length+auto.length>4?'Zone limit · Black':boxes.length?'Masked preview':'No masks · Black';
    $('area').textContent=boxes.length?(100*area(boxes)/(W*H)).toFixed(1)+'%':'100%';
    $('export').disabled=!boxes.length;
    $('verify').disabled=!session.rtl||checking;
    const end=performance.now();
    $('time').textContent=(end-now).toFixed(1)+' ms';
    frames++;
    if(end-last>=1000){$('rate').textContent=(1000*frames/(end-last)).toFixed(1)+' fps';frames=0;last=end;}
  }catch(e){
    if(stamp!==generation)return;
    if(e.message==='Size changed'||e.message==='No video'){
      stop();notice('Source changed or ended. Capture again and review the masks.');
    }else{
      ocrFailed=true;blank('Processing failed');notice('Output blanked. Check the local helper, then toggle automatic masking to retry.');
    }
  }finally{if(busy===stamp)busy=null;}
}
function stop(){
  mode='off';sourceSize='';manual=[];editState(false);
  if(stream)stream.getTracks().forEach(t=>t.stop());
  stream=null;video.srcObject=null;input.clearRect(0,0,W,H);
  $('source').textContent='No source';$('edit').disabled=true;$('ocr').checked=false;ocrFailed=false;
  blank('Stopped');stopCamera();notice('Output stopped. Choose a sample or capture a window.');
}
function loadSample(){
  stop();mode='sample';$('edit').disabled=false;
  manual=[[924,22,1240,77],[221,319,470,647],[895,319,1028,647]];
  $('source').textContent='Sample • Lab portal';
  notice('The sample uses fictional data. Choose Edit zones to change the masks.');
  processFrame();
}
$('stop').onclick=stop;$('demo').onclick=loadSample;
$('capture').onclick=async()=>{
  stop();const stamp=generation;
  try{
    const selected=await navigator.mediaDevices.getDisplayMedia({video:{frameRate:30},audio:false});
    if(generation!==stamp){selected.getTracks().forEach(t=>t.stop());return;}
    stream=selected;video.srcObject=selected;
    selected.getVideoTracks()[0].onended=()=>{if(stream===selected)stop();};
    await video.play();
    if(stream!==selected)return;
    mode='capture';$('source').textContent='Live • Selected source';$('edit').disabled=false;beginEdit();
  }catch{if(generation===stamp){stop();notice('Capture canceled or unavailable. Open in desktop Chrome or Edge and select a different window.');}}
};
$('ocr').onchange=()=>{
  ocrFailed=false;blank($('ocr').checked?'Scanning…':'Manual mode');
  notice($('ocr').checked?'OCR runs on each processed frame. It may miss information. More than four separate masks blanks the output.':'OCR off. Only manually selected zones are covered.');
};
$('output').onclick=()=>{
  if(output&&!output.closed){output.close();output=null;$('output').textContent='Open output window ↗';return;}
  output=window.open('','_blank','width=960,height=540');
  if(!output){notice('Allow pop-ups for Veil and try again.');return;}
  output.document.title='Veil — Output';
  output.document.body.style='margin:0;background:black;display:grid;place-items:center;height:100vh;overflow:hidden';
  const c=output.document.createElement('canvas');c.width=W;c.height=H;c.style='width:min(100vw,177.777vh);height:auto';
  output.document.body.append(c);toOutput();$('output').textContent='Close output window';
  output.onpagehide=()=>{$('output').textContent='Open output window ↗';};
};
$('camera').onclick=async()=>{
  if(camera){stopCamera();return;}
  $('camera').disabled=true;const stamp=generation;
  try{
    camera=await (await post('start')).json();
    if(stamp!==generation){stopCamera();return;}
    $('camera').textContent='Stop virtual camera';cameraFrame();
    notice('Select the virtual camera in your meeting. Check its preview first.');
  }catch{notice('Camera unavailable. Install the OBS virtual camera driver and close other camera senders. You can still share the output window.');}
  finally{$('camera').disabled=false;}
};
$('export').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify({width:W,height:H,boxes:regions},null,2)],{type:'application/json'}));
  a.download='veil-policy.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('verify').onclick=async()=>{
  if(!snapshot)return;
  checking=true;$('verify').disabled=true;$('checkText').textContent='Checking a snapshot…';
  const expected=bytes(filtered),now=performance.now();
  try{
    const response=await post('rtl',lastRaw||bytes(input),{'X-Regions':JSON.stringify(regions)});
    const actual=new Uint8Array(await response.arrayBuffer());
    if(actual.length!==W*H*4)throw Error();
    for(let i=0;i<actual.length;i+=4){
      if(actual[i]!==expected[i]||actual[i+1]!==expected[i+1]||actual[i+2]!==expected[i+2])throw Error('Preview mismatch');
    }
    $('checkText').textContent='PASS · 921,600 pixels and flags matched in '+Math.round(performance.now()-now)+' ms (simulation).';
  }catch{$('checkText').textContent='Check failed. Verify the simulator build and helper console.';}
  finally{checking=false;$('verify').disabled=!snapshot;}
};
let lastRaw=null;
window.addEventListener('pagehide',()=>{stop();if(output&&!output.closed)output.close();});
async function init(){
  makeSample();
  if(location.protocol==='http:'){
    try{
      session=await (await fetch('/session')).json();
      if(!session.key)throw Error();
      $('local').textContent='● Local helper online';$('camera').disabled=false;
      $('ocrText').textContent='Local OCR masks detected emails, lab IDs and rows with long numbers or selected labels. Review for misses.';
      if(session.rtl)$('checkText').textContent='Compare a snapshot with Verilated AXI hardware.';
    }catch{session={};}
  }
  loadSample();setInterval(processFrame,40);
}
init();
