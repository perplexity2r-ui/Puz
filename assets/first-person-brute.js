import * as T from 'three';
import {GLTFLoader} from './GLTFLoader.js';
export function firstPersonBrute(){
 const scene=new T.Scene(),cam=new T.PerspectiveCamera(52,1,.05,12),light=new T.HemisphereLight(0xe8f3ff,0x957367,2.2),key=new T.DirectionalLight(0xffdfbf,2.0);key.position.set(-2,3,4);scene.add(light,key);
 const belly=new T.Group(),l=new T.Group(),r=new T.Group();scene.add(belly,l,r);let ready=false,phase=0,swing=0;
 new GLTFLoader().load(new URL('./first-person-brute.glb?v=forearms',import.meta.url).href,({scene:model})=>{for(const o of [...model.children]){const group=o.name.startsWith('ArmL')?l:o.name.startsWith('ArmR')?r:belly;group.add(o);}ready=true;},undefined,e=>console.warn('Модель рук не загрузилась',e));
 return function draw(renderer,aspect,dt,speed,ground,wall,kick,pitch){
  if(!ready)return;
  if(cam.aspect!==aspect){cam.aspect=aspect;cam.updateProjectionMatrix();}
  const w=Math.tan(T.MathUtils.degToRad(cam.fov/2))*aspect;
  swing=T.MathUtils.damp(swing,ground||wall?Math.min(speed/9,1):.22,10,dt);phase+=dt*(4+speed*.68);
  const p=Math.sin(phase),push=Math.min(1,kick/.25),lookDown=T.MathUtils.clamp(-pitch,0,1);
  const fit=Math.min(1,aspect/.85);belly.scale.setScalar(.42*fit);belly.position.set(.02*p*swing,-1.74+.16*lookDown+.022*Math.cos(2*phase)*swing,-2.80);belly.rotation.x=.23;
  for(const [arm,s] of [[l,1],[r,-1]]){
   arm.scale.setScalar(.44*fit);arm.position.set(s*w*1.62,-1.065+s*p*.048*swing+.18*push,-2.51-s*p*.08*swing-.11*push);
   arm.rotation.set(.21+.16*s*p*swing-.27*push,s*.18,Math.PI-s*.18);
  }
  const clear=renderer.autoClear;renderer.autoClear=false;renderer.clearDepth();try{renderer.render(scene,cam);}finally{renderer.autoClear=clear;}
 };
}
