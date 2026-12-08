import * as T from 'three';
import {GLTFLoader} from './GLTFLoader.js';
export function createAvatar(world){
 const pivot=new T.Group(),orientation=new T.Group(),body=new T.Group(),joints=new Map();pivot.add(orientation);orientation.add(body);world.add(pivot);pivot.visible=false;
 const names={Pelvis:'J_Bip_C_Hips',Spine:'J_Bip_C_Spine',Chest:'J_Bip_C_Chest',Neck:'J_Bip_C_Neck',Head:'J_Bip_C_Head'};
 for(const side of ['L','R'])for(const [name,bone] of Object.entries({Thigh:'UpperLeg',Shin:'LowerLeg',Foot:'Foot',Clavicle:'Shoulder',UpperArm:'UpperArm',Forearm:'LowerArm'}))names[`${name}.${side}`]=`J_Bip_${side}_${bone}`;
 let loaded=false,failed=false;
 const loader=new GLTFLoader();
 const done=({scene})=>{
  scene.rotation.y=Math.PI;scene.updateMatrixWorld(true);
  const bounds=new T.Box3().setFromObject(scene,true),height=bounds.max.y-bounds.min.y;
  const scale=1.75/Math.max(.5,height);scene.scale.setScalar(scale);scene.position.y=-bounds.min.y*scale;body.add(scene);
  for(const [name,bone] of Object.entries(names)){const o=scene.getObjectByName(bone);if(o){const z=name.startsWith('UpperArm')?(name.endsWith('.L')?-1.33:1.33):0;joints.set(name,{o,rest:o.quaternion.clone(),rot:new T.Vector3(0,0,z)});o.rotateZ(z);}}
  scene.traverse(o=>{if(o.isSkinnedMesh)o.frustumCulled=false;});loaded=true;
 };
 const source=new URL('./Shiota-preview.glb?v=1',import.meta.url);
 async function loadPreview(){
  const parts=await Promise.all([0,1,2,3].map(async i=>{const response=await fetch(new URL(`./shiota-part-${i}.bin?v=1`,import.meta.url));if(!response.ok)throw Error(`Shiota: ${response.status}`);return new Uint8Array(await response.arrayBuffer());}));
  const bytes=new Uint8Array(parts.reduce((sum,p)=>sum+p.byteLength,0));let cursor=0;for(const part of parts){bytes.set(part,cursor);cursor+=part.byteLength;}
  return loader.parseAsync(bytes.buffer,new URL('./',import.meta.url).href);
 }
 const fail=e=>{failed=true;console.warn('Shiota не загрузился',e);};
 if(location.hostname.endsWith('.e2b.app')||new URLSearchParams(location.search).has('previewAvatar'))loadPreview().then(done).catch(()=>loader.load(source.href,done,undefined,fail));
 else loader.load(new URL('./Shiota.glb?v=verified-2',import.meta.url).href,done,undefined,()=>loadPreview().then(done).catch(fail));
 // Cyclic pose keys: contact, weight acceptance, passing, toe-off and swing.
 const gait=[
  [0, -.47,.20,.12,.47,.40], [.12,-.24,.39,-.08,.27,.60],
  [.28,.12,.30,-.18,-.14,.77], [.46,.52,.43,-.30,-.44,.48],
  [.58,.37,.96,.11,-.33,.36], [.73,-.19,1.14,.15,.02,.47],
  [.89,-.53,.48,.18,.42,.58], [1,-.47,.20,.12,.47,.40]
 ];
 function gaitPose(t){const k=gait.findIndex(row=>row[0]>t),a=gait[k-1],b=gait[k];let u=(t-a[0])/(b[0]-a[0]);u=u*u*(3-2*u);return a.slice(1).map((v,i)=>T.MathUtils.lerp(v,b[i+1],u));}
 const inverse=new T.Quaternion(),motion=new T.Vector3(),offset=new T.Quaternion(),angles=new T.Euler();let heading=0,phase=0,stride=0,clock=0,land=0,lastGround=false,wasActive=false,sprintWeight=0,previousVy=0,landingWeight=0;
 function pose(n,x,y,z,dt){const j=joints.get(n);if(!j)return;const k=1-Math.exp(-20*dt);j.rot.x+=(x-j.rot.x)*k;j.rot.y+=(y-j.rot.y)*k;j.rot.z+=(z-j.rot.z)*k;offset.setFromEuler(angles.set(j.rot.x,j.rot.y,j.rot.z));j.o.quaternion.copy(j.rest).multiply(offset);}
 // Pin the ankle briefly during ground contact; release smoothly before toe-off.
 const contacts={'.L':{last:1},'.R':{last:1}};
 const hipPos=new T.Vector3(),kneePos=new T.Vector3(),anklePos=new T.Vector3(),goal=new T.Vector3(),axis=new T.Vector3(),bend=new T.Vector3(),kneeGoal=new T.Vector3(),from=new T.Vector3(),to=new T.Vector3(),rotation=new T.Quaternion(),parentQ=new T.Quaternion();
 function align(bone,fromDir,toDir){
  if(fromDir.lengthSq()<1e-8||toDir.lengthSq()<1e-8)return;
  rotation.setFromUnitVectors(fromDir.normalize(),toDir.normalize());bone.parent.getWorldQuaternion(parentQ);
  rotation.premultiply(parentQ.clone().invert()).multiply(parentQ);bone.quaternion.premultiply(rotation);bone.updateWorldMatrix(false,true);
 }
 function plantFoot(side,t,enabled,groundY,contactEnd){
  const state=contacts[side],hip=joints.get('Thigh'+side)?.o,knee=joints.get('Shin'+side)?.o,foot=joints.get('Foot'+side)?.o;
  const touching=enabled&&t<contactEnd;
  if(!hip||!knee||!foot||!touching){state.point=null;state.last=t;return;}
  hip.getWorldPosition(hipPos);knee.getWorldPosition(kneePos);foot.getWorldPosition(anklePos);
  if(!state.point){state.point=anklePos.clone();state.point.y=groundY+.092;state.begin=t;}
  if(Math.abs(state.point.y-(groundY+.092))>.19||state.point.distanceToSquared(anklePos)>.36){state.point=null;state.last=t;return;}
  const w=T.MathUtils.smoothstep(t-state.begin,0,.065)*(1-T.MathUtils.smoothstep(t,contactEnd-.09,contactEnd));
  goal.copy(anklePos).lerp(state.point,w*.9);
  const upper=hipPos.distanceTo(kneePos),lower=kneePos.distanceTo(anklePos);axis.subVectors(goal,hipPos);const reach=T.MathUtils.clamp(axis.length(),Math.abs(upper-lower)+.012,upper+lower-.012);axis.normalize();
  bend.subVectors(kneePos,hipPos).addScaledVector(axis,-bend.dot(axis)).normalize();
  if(bend.lengthSq()<.1)return;
  const along=(upper*upper+reach*reach-lower*lower)/(2*reach),across=Math.sqrt(Math.max(0,upper*upper-along*along));
  kneeGoal.copy(hipPos).addScaledVector(axis,along).addScaledVector(bend,across);goal.copy(hipPos).addScaledVector(axis,reach);
  align(hip,from.subVectors(kneePos,hipPos),to.subVectors(kneeGoal,hipPos));knee.getWorldPosition(kneePos);foot.getWorldPosition(anklePos);
  align(knee,from.subVectors(anklePos,kneePos),to.subVectors(goal,kneePos));state.last=t;
 }
 return {get ready(){return loaded;},get failed(){return failed;},update({active,pos,frame,wish,yaw,velocity,ground,onWall,kick,sprinting,dt}){
  pivot.visible=active;if(!active){wasActive=false;contacts['.L'].point=contacts['.R'].point=null;return;}
  clock+=dt;pivot.position.copy(pos);pivot.quaternion.copy(frame);
  motion.copy(velocity).applyQuaternion(inverse.copy(frame).invert());const speed=Math.hypot(motion.x,motion.z),supported=ground||onWall;
  const moving=speed>.55&&supported,wanted=moving?Math.atan2(-motion.x,-motion.z):wish.lengthSq()>.05?Math.atan2(-wish.x,-wish.z):(wasActive?heading:yaw);
  if(!wasActive)heading=wanted;else heading+=Math.atan2(Math.sin(wanted-heading),Math.cos(wanted-heading))*(1-Math.exp(-12*dt));orientation.rotation.y=heading;
  if(wasActive&&ground&&!lastGround){land=.23;landingWeight=T.MathUtils.clamp(-previousVy/16,.24,1);}lastGround=ground;previousVy=velocity.y;wasActive=true;land=Math.max(0,land-dt);
  if(moving)phase=(phase+dt*T.MathUtils.clamp(speed/4.4,.60,2.75))%1;
  stride=T.MathUtils.damp(stride,moving?Math.min(1,speed/5):0,11,dt);
  sprintWeight=T.MathUtils.damp(sprintWeight,moving&&(sprinting||onWall)?1:0,9,dt);
  const cycle=phase*2*Math.PI,weight=Math.sin(cycle),air=!supported;
  const rising=T.MathUtils.smoothstep(velocity.y,-3,8),impact=Math.sin(Math.PI*Math.pow(land/.23,2))*landingWeight,push=air?T.MathUtils.smoothstep(kick,.10,.34):0;
  body.rotation.x=T.MathUtils.damp(body.rotation.x,-(.07+.16*sprintWeight)*stride+air*(.05-.15*rising),13,dt);
  body.position.y=T.MathUtils.damp(body.position.y,(supported?-.027+(.026+.019*sprintWeight)*Math.cos(cycle*2-.75)*stride:0)-impact*.11,19,dt);
  body.position.x=T.MathUtils.damp(body.position.x,weight*.031*stride,14,dt);
  pose('Pelvis',impact*.09,-.075*weight*stride,.062*Math.cos(cycle)*stride,dt);
  pose('Spine',.06*stride+impact*.18,weight*.045*stride,-.037*Math.cos(cycle)*stride,dt);
  pose('Chest',.018*Math.sin(clock*3.1),weight*.11*stride,-weight*.035*stride,dt);
  pose('Neck',-.09*sprintWeight+impact*.08,-weight*.032*stride,0,dt);
  pose('Head',-.06*stride+push*.12,-weight*.025*stride,0,dt);
  for(const [k,shift,sign] of [['.L',0,1],['.R',.5,-1]]){
   const [hip,knee,foot,arm,elbow]=gaitPose((phase+shift)%1),stretch=.9+.23*sprintWeight;
   pose('Thigh'+k,air?-.10-rising*(sign>0?.73:.38)+push*.32:hip*stride*stretch-impact*.36,0,sign*.045*stride,dt);
   pose('Shin'+k,air?.19+rising*.56-push*.14:knee*stride+impact*.62,0,0,dt);
   pose('Foot'+k,air?-.16+push*.31:foot*stride-impact*.14,0,0,dt);
   pose('Clavicle'+k,0,0,sign*(.04*stride+.09*push),dt);
   pose('UpperArm'+k,air?-.18-rising*.46+push*.58:arm*stride*stretch+impact*.29,0,sign*(-1.33+(air?.31+.18*push:.055*stride)),dt);
   pose('Forearm'+k,0,-sign*(air?.24+rising*.5:.10+elbow*stride),0,dt);
  }
  if(loaded){pivot.updateMatrixWorld(true);for(const [k,shift] of [['.L',0],['.R',.5]])plantFoot(k,(phase+shift)%1,ground&&moving&&!onWall&&stride>.35,pos.y,.41-.11*sprintWeight);}
 }};
}
