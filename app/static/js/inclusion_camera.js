const version='0.10.21';
const base=`https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${version}`;
const modelURL='https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
const $=id=>document.getElementById(id);
const video=$('lsm-video'),canvas=$('lsm-overlay'),ctx=canvas.getContext('2d');
const start=$('lsm-camera-start'),stop=$('lsm-camera-stop'),status=$('lsm-camera-status'),count=$('lsm-hand-count');
let stream=null,model=null,raf=0,generation=0,lastFrame=-1,lastTime=0,lastCount=-1;
const edges=[[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[0,17],[17,18],[18,19],[19,20]];
function release(message='Cámara apagada.'){
  generation++;cancelAnimationFrame(raf);raf=0;
  stream?.getTracks().forEach(t=>t.stop());stream=null;video.pause();video.srcObject=null;
  if(model){try{model.close();}catch(_){}model=null;}
  ctx.clearRect(0,0,canvas.width,canvas.height);start.disabled=false;stop.disabled=true;lastCount=-1;count.textContent='Manos detectadas: —';status.textContent=message;window.dispatchEvent(new Event('ippliap:hand-stop'));
}
function draw(hands){
  const w=video.videoWidth,h=video.videoHeight;if(!w||!h)return;
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
  ctx.clearRect(0,0,w,h);const feedback=document.getElementById('lsm-guided-feedback')?.dataset.state;ctx.strokeStyle=feedback==='match'?'#52ff7b':feedback==='different'?'#ff6565':'#f6ec4f';ctx.lineWidth=Math.max(2,w/240);ctx.fillStyle='#f6ec4f';
  for(const points of hands){if(points.length!==21)continue;for(const [a,b] of edges){ctx.beginPath();ctx.moveTo(points[a].x*w,points[a].y*h);ctx.lineTo(points[b].x*w,points[b].y*h);ctx.stroke();}for(const p of points){ctx.beginPath();ctx.arc(p.x*w,p.y*h,Math.max(2.5,w/150),0,Math.PI*2);ctx.fill();}}
  if(lastCount!==hands.length){lastCount=hands.length;count.textContent=`Manos detectadas: ${hands.length} de 2`;}
}
function loop(now,id){if(id!==generation||!model||!stream)return;try{if(video.readyState>=2&&video.currentTime!==lastFrame&&now-lastTime>=100){lastFrame=video.currentTime;lastTime=now;const result=model.detectForVideo(video,now);draw(result.landmarks||[]);const world=result.worldLandmarks||[];window.dispatchEvent(new CustomEvent('ippliap:hand-frame',{detail:world}));const live=$('inc-live-letter'),message=$('inc-live-status');if(live&&message&&live.dataset.classifierReady!=='true'){if(message.textContent!=='Reconocimiento no disponible. Recarga la página.')message.textContent='Reconocimiento no disponible. Recarga la página.';}else if((result.landmarks||[]).length&&!world.length&&message){message.textContent='Mano visible, pero sin datos suficientes para reconocer letras.';}}raf=requestAnimationFrame(t=>loop(t,id));}catch(e){console.error('LSM hand tracking:',e);release('No se pudo continuar el seguimiento. Vuelve a activar la cámara.');}}
async function activate(){
  if(start.disabled)return;
  if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){status.textContent='Abre el sistema en un navegador compatible y una conexión segura.';return;}
  const id=++generation;start.disabled=true;stop.disabled=false;status.textContent='Solicitando permiso de cámara…';
  try{
    const acquired=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:640},height:{ideal:480},frameRate:{ideal:20,max:30},facingMode:'user'}});
    if(id!==generation){acquired.getTracks().forEach(t=>t.stop());return;}
    stream=acquired;video.srcObject=stream;for(const track of stream.getVideoTracks())track.addEventListener('ended',()=>{if(id===generation)release('La cámara dejó de estar disponible.');},{once:true});await video.play();if(id!==generation)return;
    status.textContent='Preparando cámara…';
    const {FilesetResolver,HandLandmarker}=await import(`${base}/vision_bundle.mjs`);if(id!==generation)return;
    const vision=await FilesetResolver.forVisionTasks(`${base}/wasm`);if(id!==generation)return;
    const loaded=await HandLandmarker.createFromOptions(vision,{baseOptions:{modelAssetPath:modelURL,delegate:'CPU'},runningMode:'VIDEO',numHands:2,minHandDetectionConfidence:0.5,minHandPresenceConfidence:0.5,minTrackingConfidence:0.5});
    if(id!==generation){loaded.close();return;}model=loaded;lastFrame=-1;lastTime=0;status.textContent='Cámara activa.';raf=requestAnimationFrame(t=>loop(t,id));
  }catch(e){if(id!==generation)return;console.error('LSM camera:',e);let message='No se pudo iniciar la detección. Revisa Internet y los permisos.';if(e.name==='NotAllowedError')message='Permiso de cámara denegado. Habilítalo en el navegador.';if(e.name==='NotFoundError')message='No se encontró ninguna cámara.';if(e.name==='NotReadableError')message='La cámara está ocupada o no está disponible.';release(message);}
}
start.addEventListener('click',activate);stop.addEventListener('click',()=>release());window.addEventListener('pagehide',()=>release());document.addEventListener('visibilitychange',()=>{if(document.hidden&&!start.disabled)release('Cámara pausada al salir de la pestaña.');});
