import * as T from '../three.js';
import {TransformControls} from './TransformControls.js';
const STORE='bubble-layout-city-2x', MAX=800;
const $=s=>document.querySelector(s);
const clamp=(x,min,max)=>Math.min(max,Math.max(min,x));
export function mapEditor({scene,camera,canvas,items,replace,labels,test,onOpen,onClose,selectionTarget}){
 const panel=$('#editor-panel'), list=$('#editor-objects'), type=$('#editor-type'), note=$('#editor-note'), selectedText=$('#editor-selection');
 const inputs=['x','y','z','angle','scale'].map(k=>$(k==='scale'?'#editor-scale-input':'#editor-'+k));
 const held=new Set(),front=new T.Vector3(),side=new T.Vector3(),step=new T.Vector3(),aim=new T.Vector3();let looking=false,last=0;
 const flightKeys=new Set(['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Space','KeyQ','KeyE','ShiftLeft','ShiftRight']);
 window.addEventListener('keydown',e=>{if(opened&&!/^(INPUT|SELECT|TEXTAREA)$/.test(e.target?.tagName)&&flightKeys.has(e.code)&&!e.ctrlKey&&!e.metaKey&&!e.altKey){held.add(e.code);e.preventDefault();}});
 window.addEventListener('keyup',e=>held.delete(e.code));window.addEventListener('blur',()=>{held.clear();looking=false;});
 canvas.addEventListener('contextmenu',e=>{if(opened)e.preventDefault();});
 canvas.addEventListener('pointerdown',e=>{if(opened&&e.button===2){looking=true;canvas.focus();canvas.setPointerCapture(e.pointerId);}});
 canvas.addEventListener('pointermove',e=>{if(!opened||!looking)return;camera.rotation.order='YXZ';camera.rotation.y-=e.movementX*.003;camera.rotation.x=clamp(camera.rotation.x-e.movementY*.003,-1.54,1.54);camera.rotation.z=0;});
 const endLook=()=>{looking=false;};canvas.addEventListener('pointerup',endLook);canvas.addEventListener('lostpointercapture',endLook);canvas.addEventListener('pointercancel',endLook);
 window.addEventListener('keydown',e=>{if(opened&&(e.code==='ControlLeft'||e.code==='ControlRight'||e.code==='MetaLeft'||e.code==='MetaRight'))held.clear();});
 function fly(){const now=performance.now(),dt=Math.min(.05,(now-last)/1000);last=now;if(gizmo.dragging||!held.size)return;
  camera.getWorldDirection(front);front.y=0;front.normalize();side.set(-front.z,0,front.x);step.set(0,0,0);
  if(held.has('KeyW')||held.has('ArrowUp'))step.add(front);if(held.has('KeyS')||held.has('ArrowDown'))step.sub(front);if(held.has('KeyA')||held.has('ArrowLeft'))step.sub(side);if(held.has('KeyD')||held.has('ArrowRight'))step.add(side);
  if(held.has('Space')||held.has('KeyE'))step.y+=1;if(held.has('KeyQ'))step.y-=1;
  camera.position.addScaledVector(step.normalize(),dt*(held.has('ShiftLeft')||held.has('ShiftRight')?80:25));camera.position.y=clamp(camera.position.y,-25,520);
 }
 const gizmo=new TransformControls(camera,canvas);gizmo.enabled=false;gizmo.visible=false;gizmo.showX=true;gizmo.showY=true;gizmo.showZ=true;gizmo.setMode('translate');gizmo.setSize(.84);scene.add(gizmo);
 const ray=new T.Raycaster(), ndc=new T.Vector2();let opened=false,selection=null,before=null,refreshing=false,original=[],undo=[],down=null,dirty=false;
 const fmt=n=>Math.round(n*100)/100;
 function record(r){let p=r.mesh.position;return {id:r.id,kind:r.kind,shape:r.shapeIndex??0,x:fmt(p.x),y:fmt(p.y),z:fmt(p.z),angle:fmt(T.MathUtils.radToDeg(r.mesh.rotation.y)),scale:fmt(r.mesh.scale.x),phase:r.phase??0,anchor:!!r.anchor};}
 function snapshot(){return items().map(record);}
 function say(s){note.textContent=s;}
 function label(r){return r.kind==='bubble'?'Пузырь для отскока':r.kind==='tower'?'Здание · башня':labels()[r.shapeIndex]||'Парящий обломок';}
 function choose(r,focus=false){selection=r||null;gizmo.detach();if(opened&&r)gizmo.attach(r.mesh);sync();if(r&&focus){const v=r.mesh.position;camera.position.copy(v).add(new T.Vector3(17,13,24).multiplyScalar(r.kind==='tower'?1.7:1));camera.lookAt(v);}}
 function sync(){refreshing=true;list.replaceChildren();for(const kind of ['bubble','block','tower']){
   const g=document.createElement('optgroup');g.label={bubble:'Пузыри',block:'Обломки',tower:'Добавленные здания'}[kind];const rows=items().filter(r=>r.kind===kind);rows.forEach((r,i)=>{const o=new Option(`${i+1}. ${label(r)}`,r.id,false,r===selection);g.append(o);});if(rows.length)list.append(g);
  }
  if(!selection)list.selectedIndex=-1;selectedText.textContent=selection?label(selection):'Ничего не выбрано';$('#editor-count').textContent=`${items().length} объектов`;
  for(const e of inputs)e.disabled=!selection;if(selection){let r=record(selection);inputs.forEach((e,i)=>e.value=r[['x','y','z','angle','scale'][i]]);}else inputs.forEach(e=>e.value='');
  $('#editor-delete').disabled=$('#editor-copy').disabled=$('#editor-focus').disabled=!selection;$('#editor-undo').disabled=!undo.length;refreshing=false;
 }
 const mark=()=>{dirty=true;$('#editor-save').textContent='Сохранить изменения';};
 function push(prev=snapshot()){undo.push(prev);if(undo.length>24)undo.shift();mark();}
 function apply(rec){const id=selection?.id;gizmo.detach();replace(rec);choose(items().find(a=>a.id===id));}
 function validate(data){const xs=data?.objects;if(data?.version!==1||!Array.isArray(xs)||xs.length>MAX)throw Error('Неверный формат или слишком много объектов');const ids=new Set();return xs.map((r,i)=>{
  if(!r||!['bubble','block','tower'].includes(r.kind)||!['x','y','z','angle','scale'].every(k=>Number.isFinite(r[k])))throw Error('Некорректный объект '+(i+1));
  if(r.kind==='block'&&(!Number.isInteger(r.shape)||r.shape<0||r.shape>=labels().length))throw Error('Неизвестный тип обломка');
  const id=String(r.id??'object-'+i).slice(0,80);if(ids.has(id))throw Error('Повторяющийся ID');ids.add(id);return {...r,id,x:clamp(r.x,-600,600),y:clamp(r.y,-5,320),z:clamp(r.z,-640,350),angle:r.angle%360,scale:clamp(r.scale,.15,5),phase:Number.isFinite(r.phase)?r.phase%6.29:0};
 });}
 function save(){try{localStorage.setItem(STORE,JSON.stringify({version:1,objects:snapshot()}));dirty=false;$('#editor-save').textContent='Сохранить';say('Сохранено в этом браузере.');}catch{say('Хранилище недоступно. Скачай расстановку в JSON.');}}
 function init(){original=snapshot();labels().forEach((n,i)=>type.add(new Option(n,'block:'+i)));type.add(new Option('Здание · башня','tower'));try{const v=localStorage.getItem(STORE);if(v)apply(validate(JSON.parse(v)));}catch{}sync();}
 function open(){if(opened)return;onOpen();opened=true;panel.hidden=false;gizmo.enabled=true;gizmo.visible=true;camera.far=1250;camera.updateProjectionMatrix();const at=selectionTarget();camera.position.copy(at).add(new T.Vector3(40,40,60));camera.lookAt(at);last=performance.now();canvas.focus();choose(selection);say('WASD — полёт, пробел или E — вверх, Q — вниз. Зажми ПКМ для обзора.');}
 function close(play=false){if(!opened)return;const r=selection;choose(null);opened=false;held.clear();looking=false;gizmo.enabled=false;gizmo.visible=false;panel.hidden=true;onClose();if(play)test(r);}
 function add(copy=false){if(items().length>=MAX){say('Достигнут предел в '+MAX+' объектов');return;}
  const [kind,shape]=type.value.split(':');const v=camera.getWorldDirection(aim).multiplyScalar(14).add(camera.position);const r=copy&&selection?record(selection):{kind,shape:Number(shape)||0,x:v.x,y:kind==='tower'?0:Math.max(1,v.y+3),z:v.z,angle:0,scale:kind==='bubble'?1.3:1,phase:Math.random()*6,anchor:true};
  if(copy){r.x+=3;r.z+=2;}r.id='new-'+Date.now().toString(36)+Math.random().toString(36).slice(2,7);push();apply([...snapshot(),r]);choose(items().find(x=>x.id===r.id));say('Перетащи стрелки, чтобы разместить объект.');}
 $('#edit-map').onclick=open;$('#editor-exit').onclick=()=>close();$('#editor-play').onclick=()=>close(true);$('#editor-add').onclick=()=>add();$('#editor-copy').onclick=()=>add(true);$('#editor-focus').onclick=()=>choose(selection,true);
 $('#editor-delete').onclick=()=>{if(!selection)return;const id=selection.id;push();apply(snapshot().filter(r=>r.id!==id));};
 $('#editor-undo').onclick=()=>{if(!undo.length)return;apply(undo.pop());mark();say('Последнее действие отменено.');};$('#editor-save').onclick=save;
 $('#editor-reset').onclick=()=>{if(!confirm('Вернуть исходную расстановку? Это действие можно отменить.'))return;push();apply(original);say('Исходная расстановка восстановлена.');};
 $('#editor-export').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify({version:1,objects:snapshot()},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='bubble-map.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);};
 $('#editor-import').onclick=()=>$('#editor-file').click();$('#editor-file').onchange=async e=>{try{if(e.target.files[0]){const data=validate(JSON.parse(await e.target.files[0].text()));push();apply(data);say('Расстановка загружена. Нажми «Сохранить», чтобы оставить её в браузере.');}}catch(err){say('Не удалось открыть файл: '+err.message);}finally{e.target.value='';}};
 list.onchange=()=>choose(items().find(r=>r.id===list.value),true);
 inputs.forEach(e=>e.onchange=()=>{if(!selection||refreshing)return;const [x,y,z,a,k]=inputs.map(q=>q.valueAsNumber);if(![x,y,z,a,k].every(Number.isFinite)){sync();return;}push();const id=selection.id;apply(snapshot().map(r=>r.id===id?{...r,x:clamp(x,-600,600),y:clamp(y,-5,320),z:clamp(z,-640,350),angle:a%360,scale:clamp(k,.15,5)}:r));});
 for(const m of ['translate','rotate','scale'])$('#editor-'+m).onclick=()=>setMode(m);
 function setMode(mode){gizmo.setMode(mode);gizmo.showX=gizmo.showZ=mode!=='rotate';gizmo.showY=true;for(const m of ['translate','rotate','scale'])$('#editor-'+m).setAttribute('aria-pressed',String(m===mode));}
 gizmo.addEventListener('dragging-changed',e=>{if(e.value)before=snapshot();else if(before){const r=selection;const data=snapshot();if(r&&gizmo.mode==='scale'){const prior=before.find(p=>p.id===r.id)?.scale||1;const dims=[r.mesh.scale.x,r.mesh.scale.y,r.mesh.scale.z];const k=dims.reduce((a,b)=>Math.abs(b-prior)>Math.abs(a-prior)?b:a,prior);const item=data.find(p=>p.id===r.id);item.scale=clamp(k,.15,5);}push(before);before=null;apply(validate({version:1,objects:data}));}});
 canvas.addEventListener('pointerdown',e=>{if(opened&&e.button===0&&!gizmo.axis)down=[e.clientX,e.clientY];});
 canvas.addEventListener('pointerup',e=>{if(!opened||!down||e.button!==0)return;const prev=down;down=null;if(gizmo.dragging||Math.hypot(e.clientX-prev[0],e.clientY-prev[1])>5)return;const rect=canvas.getBoundingClientRect();ndc.set((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2);ray.setFromCamera(ndc,camera);const all=items(), hit=ray.intersectObjects(all.map(r=>r.mesh),true)[0];if(hit){let o=hit.object;while(o&&!all.some(r=>r.mesh===o))o=o.parent;choose(all.find(r=>r.mesh===o));}else choose(null);});
 window.addEventListener('keydown',e=>{if(!opened||/^(INPUT|SELECT|TEXTAREA)$/.test(e.target?.tagName))return;if(e.code==='Escape'){choose(null);return;}if(e.code==='Delete')$('#editor-delete').click();if(e.code==='KeyG')setMode('translate');if(e.code==='KeyR'&&!e.ctrlKey)setMode('rotate');if(e.code==='KeyS'&&!e.ctrlKey)setMode('scale');if(e.code==='KeyZ'&&(e.ctrlKey||e.metaKey)){e.preventDefault();$('#editor-undo').click();}});
 return {init,open,close,gizmo,get openNow(){return opened;},update(){if(opened)fly();}};
}
