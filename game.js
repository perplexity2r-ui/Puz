import {createAvatar} from './assets/player-avatar.js?v=shiota-user-fbx-12';
import {createMultiplayer} from './assets/multiplayer.js?v=radmin-lan-1';
import * as T from './three.js';
import {mapEditor} from './assets/map-editor.js?v=city-2x';
import {mergeGeometries} from './utils/BufferGeometryUtils.js';
import {bounceBubbles} from './assets/bounce-bubbles.js?v=soap-elasticity';
import { lighting, atmosphere } from './assets/lighting.js?v=double-draw-distance';
import { acceleratedRaycast, computeBoundsTree } from './assets/mesh-bvh.js';
const CITY_SCALE=2;
const $=q=>document.querySelector(q), canvas=$('#scene'), play=$('#play'), menu=$('#menu'), status=$('#loading'), hud=$('#notice');
const boot=window.gameBoot;
if(boot)boot.stage='loading';
let renderer,contextLost=false,visualFailed=false,drawn=false;
const lite=matchMedia('(pointer:coarse)').matches||/(?:^|[?&])lite=1(?:&|$)/.test(location.search);
let quality=Math.min(devicePixelRatio||1,lite?1:1.28),slowFrames=0;
try{renderer=new T.WebGLRenderer({canvas,antialias:!lite,powerPreference:'high-performance'});}catch(err){boot?.error('Браузер не смог запустить WebGL. Попробуйте открыть игру в отдельной вкладке и проверить, включено ли аппаратное ускорение.');throw err;}
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();contextLost=true;document.documentElement.classList.remove('game-drawn');boot?.show('Графический контекст прервался. Ждём восстановления; если экран не вернётся, перезагрузите игру.');});
canvas.addEventListener('webglcontextrestored',()=>{contextLost=false;quality=Math.min(quality,.9);renderer.setPixelRatio(quality);drawn=false;boot?.clear();});
renderer.setPixelRatio(quality);renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=.99;
const world=new T.Scene(), camera=new T.PerspectiveCamera(72,1,.11,2500);world.background=new T.Color(0x9cc3cc);world.fog=new T.Fog(0xe9cdb5,630,1280);
world.add(new T.HemisphereLight(0xcae4ff,0x414a60,1.17));const sun=new T.DirectionalLight(0xffc08b,3.10);sun.position.set(-73,28,62.3);world.add(sun);
const {sky,water:ocean,reflectScene,setShore}=lighting(world);
const bounce=bounceBubbles(world), trailStart=new T.Vector3(), bounceDir=new T.Vector3();
// Draw the nearest window surface only. Opaque interiors are already in the color buffer.
// The depth pass stops several façades from tinting each other through the same window.
const glassSurface=new T.ShaderMaterial({uniforms:{cityFogColor:{value:world.fog.color},cityFogNear:{value:world.fog.near},cityFogFar:{value:world.fog.far}},transparent:true,depthWrite:false,depthTest:true,depthFunc:T.EqualDepth,side:T.DoubleSide,forceSinglePass:true,vertexColors:true,vertexShader:`
 varying vec3 wp;varying vec3 tint;
 void main(){wp=(modelMatrix*vec4(position,1.)).xyz;tint=color;vec4 mvPosition=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*mvPosition;}`,
 fragmentShader:`uniform vec3 cityFogColor;uniform float cityFogNear,cityFogFar;varying vec3 wp;varying vec3 tint;${atmosphere}
 void main(){
  vec3 view=cameraPosition-wp;float dist=length(view);view/=max(.001,dist);
  vec3 n=normalize(cross(dFdx(wp),dFdy(wp)));if(dot(n,view)<0.)n=-n;
  float grazing=pow(1.-clamp(dot(n,view),0.,1.),2.5);
  vec3 reflected=reflect(-view,n);
  vec3 sky=reflected.y>0.?skyColor(reflected):mix(vec3(.025,.16,.15),skyColor(normalize(vec3(reflected.x,.02,reflected.z))),pow(1.+reflected.y,3.));
  float glint=pow(max(0.,dot(reflected,normalize(vec3(-.40,.79,.45)))),48.);
  float haze=smoothstep(32.,150.,dist);
  vec3 c=mix(tint*.42,sky,.38+.47*grazing)+glint*.38;
  float opacity=clamp(.34+.52*grazing+.24*haze,.0,.94);
  float mist=smoothstep(cityFogNear,cityFogFar,dist);
  gl_FragColor=vec4(mix(c,cityFogColor,mist),mix(opacity,1.,mist));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
 }`});
const glassCollision=new T.MeshBasicMaterial({side:T.DoubleSide});
const glassDepth=new T.ShaderMaterial({vertexShader:glassSurface.vertexShader,fragmentShader:"void main(){gl_FragColor=vec4(0.);}",vertexColors:true,colorWrite:false,depthWrite:true,depthTest:true,transparent:true,side:T.DoubleSide,forceSinglePass:true,blending:T.NoBlending});
const layers=[new T.MeshStandardMaterial({vertexColors:true,roughness:.84,flatShading:true,side:T.DoubleSide}),glassSurface,new T.MeshStandardMaterial({vertexColors:true,roughness:.82,flatShading:true,side:T.DoubleSide})];
layers.push(layers[0],layers[0]);
// Three scales of pigment wash, pooled edges and paper grain on the actual surfaces.
const paintTexture=new T.TextureLoader().load('./assets/watercolor-grain.png');paintTexture.wrapS=paintTexture.wrapT=T.RepeatWrapping;paintTexture.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
function detailMaterial(material,strength){material.onBeforeCompile=shader=>{
 shader.uniforms.paintMap={value:paintTexture};
 shader.vertexShader='varying vec3 paintP;\n'+shader.vertexShader.replace('#include <project_vertex>',`#include <project_vertex>
 vec4 paintVert=vec4(transformed,1.);
 #ifdef USE_INSTANCING
 paintVert=instanceMatrix*paintVert;
 #endif
 paintP=(modelMatrix*paintVert).xyz;`);
 shader.fragmentShader=`varying vec3 paintP;uniform sampler2D paintMap;\n`+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
 vec3 face=abs(normalize(cross(dFdx(paintP),dFdy(paintP))));
 vec2 brush=face.y>max(face.x,face.z)?paintP.xz:face.x>face.z?paintP.zy:paintP.xy;
 vec3 wash=texture2D(paintMap,brush*vec2(.112,.088)).rgb;
 vec3 granule=texture2D(paintMap,brush*1.08+vec2(.17,.31)).rgb;
 float closeup=1.-smoothstep(23.,112.,distance(cameraPosition,paintP));
 float grain=(granule.b-.55)*closeup;
 float load=(wash.r-.61)*${strength.toFixed(2)};
 vec3 pigment=mix(vec3(.61,.79,.87),vec3(1.13,.97,.75),smoothstep(.28,.80,wash.g));
 float sunBleach=smoothstep(.62,.91,wash.r)*.25*${strength.toFixed(2)};
 vec3 base=mix(diffuseColor.rgb,diffuseColor.rgb*.65+vec3(.13,.13,.11),.22);
 diffuseColor.rgb=mix(base*(1.+load*.95+grain*.63)*mix(vec3(1.),pigment,.64*${strength.toFixed(2)}),vec3(.72,.69,.56),sunBleach);
 float wet=1.-smoothstep(.2,3.4,paintP.y);diffuseColor.rgb*=mix(vec3(1.),vec3(.57,.74,.73),wet*.64);`)
 .replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
 roughnessFactor=clamp(roughnessFactor+.11+grain*.24-wet*.22,.29,1.);`);
 };material.customProgramCacheKey=()=>`painted-city-${strength}`;}
detailMaterial(layers[0],1.15);detailMaterial(layers[2],.76);
const interiorMat=new T.MeshStandardMaterial({vertexColors:true,roughness:.77,flatShading:true,side:T.DoubleSide});detailMaterial(interiorMat,.72);
const interiorRender=[],interiorGrid=new Map(),GRID=24;
function insertProxy(g,W){
 const m=new T.Mesh(g,interiorMat);m.matrixAutoUpdate=false;m.matrix.copy(W);m.matrixWorld.copy(W);m.raycast=acceleratedRaycast;
 const b=g.boundingBox.clone().applyMatrix4(W);m.userData.interior=true;m.userData.worldBox=b;m.userData.rotNormal=new T.Matrix3().getNormalMatrix(W);
 for(let x=Math.floor(b.min.x/GRID);x<=Math.floor(b.max.x/GRID);x++)for(let z=Math.floor(b.min.z/GRID);z<=Math.floor(b.max.z/GRID);z++){
  const k=x+','+z;if(!interiorGrid.has(k))interiorGrid.set(k,[]);interiorGrid.get(k).push(m);
 }
}
function roomGeometry(buffer){
 const d=new DataView(buffer);if(d.getUint32(0,true)!==0x4d4f4f52)throw Error('Invalid interior asset');let p=8;
 for(let n=d.getUint32(4,true);n>0;n--){const vc=d.getUint32(p,true),ic=d.getUint32(p+4,true),count=d.getUint32(p+8,true);p+=12;
  const v=new Float32Array(vc*3);for(let k=0;k<v.length;k++,p+=4)v[k]=d.getFloat32(p,true);
  const color=new Uint8Array(buffer,p,vc*3).slice();p+=vc*3;const index=new Uint16Array(ic);for(let k=0;k<ic;k++,p+=2)index[k]=d.getUint16(p,true);
  const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(v,3));g.setAttribute('color',new T.BufferAttribute(color,3,true));g.setIndex(new T.BufferAttribute(index,1));g.computeBoundingBox();g.computeBoundingSphere();
  const chunks=new Map();for(let k=0;k<count;k++){
   const values=[];for(let i=0;i<16;i++,p+=4)values.push(d.getFloat32(p,true));for(let j=0;j<16;j++)if(j%4!==3)values[j]*=CITY_SCALE;const m=new T.Matrix4().fromArray(values);
   const key=Math.floor(values[12]/39)+','+Math.floor(values[13]/24)+','+Math.floor(values[14]/39);if(!chunks.has(key))chunks.set(key,[]);chunks.get(key).push(m);insertProxy(g,m);
  }
  for(const ts of chunks.values()){
   const ins=new T.InstancedMesh(g,interiorMat,ts.length);const bound=new T.Box3();ts.forEach((m,i)=>{ins.setMatrixAt(i,m);bound.union(g.boundingBox.clone().applyMatrix4(m));});ins.instanceMatrix.needsUpdate=true;ins.computeBoundingSphere();ins.visible=false;world.add(ins);interiorRender.push({ins,bound});
  }
 }
}
const city=[], colliders=[], airBlocks=[];const vec=a=>new T.Vector3(...a), pos=new T.Vector3(), vel=new T.Vector3(), wish=new T.Vector3(), f=new T.Vector3(), r=new T.Vector3(), temp=new T.Vector3();
const ray=new T.Raycaster();ray.firstHitOnly=true;const down=new T.Vector3(0,-1,0), upDir=new T.Vector3(0,1,0), origin=new T.Vector3(), direction=new T.Vector3();let nearby=[];
let roofs,start,checkpoint,spawnYaw,active=false,ready=false,clock=0,ground=false,support=null,yaw=0,pitch=-.15,jump=false,noticeUntil=0;
const keys=new Set(), touch=matchMedia('(pointer:coarse)').matches;
function alertText(t,seconds=3){hud.textContent=t;noticeUntil=clock+seconds;}
let prefabs=[];const towers=[];
function addSkyBlock(i,x,y,z,k,turn,phase,anchor,id){
 const [g,w,d]=prefabs[i];const mesh=new T.Mesh(g,layers[0]);mesh.raycast=acceleratedRaycast;mesh.rotation.y=turn;mesh.scale.setScalar(k);mesh.updateMatrix();const shape=g.boundingBox.clone().applyMatrix4(mesh.matrix);mesh.position.set(x,y,z);mesh.updateMatrixWorld(true);world.add(mesh);
 const b={id,kind:'block',shapeIndex:i,mesh,g:mesh,x,y,z,home:new T.Vector3(x,y,z),base:y,phase,anchor,bounds:shape,w:w*k,d:d*k,air:true};mesh.userData.worldBox=shape.clone().translate(mesh.position);mesh.userData.rotNormal=new T.Matrix3().getNormalMatrix(mesh.matrixWorld);mesh.userData.movingSlab=b;airBlocks.push(b);return b;
}
function makeSky(data){
 prefabs=data.meshes.map(a=>{const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(a.p,3));g.setAttribute('color',new T.BufferAttribute(new Uint8Array(a.c),3,true));g.setIndex(new T.BufferAttribute(new Uint16Array(a.i),1));g.computeBoundingBox();g.computeBoundingSphere();return [g,a.w,a.d,a.name];});
 data.blocks.forEach(([shape,x,y,z,k,angle,phase,anchor],i)=>addSkyBlock(shape,x*CITY_SCALE,y*CITY_SCALE,z*CITY_SCALE,k*CITY_SCALE,angle,phase,anchor,'block-'+i));
}
let towerKit;
function towerGeometry(){
 if(towerKit)return towerKit;const groups=[];const structure=[];
 function slab(x,y,z,w,h,d,color,solid=false){const g=new T.BoxGeometry(w,h,d);g.translate(x,y,z);const c=new T.Color(color),v=g.getAttribute('position'),ink=new Float32Array(v.count*3);for(let i=0;i<v.count;i++){ink[i*3]=c.r;ink[i*3+1]=c.g;ink[i*3+2]=c.b;}g.setAttribute('color',new T.BufferAttribute(ink,3));groups.push(g);if(solid)structure.push(g);}
 slab(0,15,0,13.1,33,11.1,0x879494,true);
 for(let i=0;i<9;i++){let y=1.6+i*3.42;slab(0,y,0,13.6,.50,11.6,i%2===0?0xb4b5a3:0x89978d);
 for(const side of [-1,1]){slab(0,y+1.35,side*5.58,12.7,1.95,.10,0x3d6468);slab(side*6.59,y+1.35,0,.10,1.95,10.8,0x3d6468);for(let j=-2;j<=2;j++){slab(j*2.45,y+1.35,side*5.65,.085,1.96,.10,0xb9bbb0);slab(side*6.65,y+1.35,j*1.95,.09,1.96,.085,0xb9bbb0);}}}
 slab(0,31.58,0,13.7,.20,11.7,0x929a91,true);slab(-4.8,32.04,3.6,2.8,.72,2.0,0x9eaa98,true);slab(-4.4,32.45,3.4,2,.15,1.4,0x5b794f);
 const visual=mergeGeometries(groups),collider=mergeGeometries(structure);visual.computeBoundingBox();collider.computeBoundingBox();collider.computeBoundingSphere();groups.forEach(g=>g.dispose());towerKit={visual,collider};return towerKit;
}
function addTower(r){const {visual,collider}=towerGeometry();const mesh=new T.Mesh(visual,layers[0]);mesh.position.set(r.x,r.y,r.z);mesh.rotation.y=T.MathUtils.degToRad(r.angle);mesh.scale.setScalar(r.scale);world.add(mesh);mesh.updateMatrixWorld(true);const proxy=new T.Mesh(collider,layers[0]);proxy.matrixAutoUpdate=false;proxy.matrix.copy(mesh.matrixWorld);proxy.matrixWorld.copy(mesh.matrixWorld);proxy.raycast=acceleratedRaycast;proxy.userData.worldBox=collider.boundingBox.clone().applyMatrix4(proxy.matrixWorld);proxy.userData.rotNormal=new T.Matrix3().getNormalMatrix(proxy.matrixWorld);const item={...r,mesh,proxy};towers.push(item);return item;}
function restoreLayout(rows){for(const b of [...airBlocks,...bounce.list,...towers])world.remove(b.mesh);airBlocks.length=0;bounce.list.length=0;towers.length=0;support=null;
 for(const r of rows){if(r.kind==='bubble'){const b=bounce.add(r.x,r.y,r.z,r.scale);b.id=r.id;b.phase=r.phase||0;}
 else if(r.kind==='block')addSkyBlock(r.shape,r.x,r.y,r.z,r.scale,T.MathUtils.degToRad(r.angle),r.phase||0,r.anchor,r.id);else addTower(r);}
}
const editor=mapEditor({scene:world,camera,canvas,items:()=>[...bounce.list,...airBlocks,...towers],replace:restoreLayout,labels:()=>prefabs.map(x=>x[3]),selectionTarget:()=>start.clone().add(new T.Vector3(3,0,-15)),
 onOpen:()=>{pause();menu.hidden=true;for(const b of [...airBlocks,...bounce.list])b.mesh.position.copy(b.home);for(const b of bounce.list)b.mesh.scale.setScalar(b.r);},onClose:()=>{menu.hidden=false;},test:()=>{reset(start);yaw=spawnYaw;pitch=-.15;enter(touch?'touch':'free');if(!touch)lockMouse();}});
function drift(t){
 for(const b of airBlocks){const ex=b.x,ey=b.y,ez=b.z,p=b.phase;
  b.x=b.home.x+Math.sin(t*.40+p)*(b.anchor?.29:1.07);b.y=b.base+Math.sin(t*.67+p)*(b.anchor?.32:.78);b.z=b.home.z+Math.cos(t*.32+p)*(b.anchor?.26:.88);
  b.mesh.position.set(b.x,b.y,b.z);b.mesh.updateMatrixWorld(true);b.mesh.userData.worldBox.copy(b.bounds).translate(b.mesh.position);
  if(support===b){pos.x+=b.x-ex;pos.y+=b.y-ey;pos.z+=b.z-ez;}
 }
}
function inspect(v){
 nearby=colliders.filter(m=>v.x>=m.geometry.boundingBox.min.x-7&&v.x<=m.geometry.boundingBox.max.x+7&&v.z>=m.geometry.boundingBox.min.z-7&&v.z<=m.geometry.boundingBox.max.z+7);
 const unique=new Set();for(let x=Math.floor((v.x-4)/GRID);x<=Math.floor((v.x+4)/GRID);x++)for(let z=Math.floor((v.z-4)/GRID);z<=Math.floor((v.z+4)/GRID);z++)for(const m of interiorGrid.get(x+','+z)||[]){const b=m.userData.worldBox;if(b.min.y<v.y+5&&b.max.y>v.y-5)unique.add(m);}
 nearby.push(...unique);for(const b of towers){const q=b.proxy.userData.worldBox;if(v.x>q.min.x-3&&v.x<q.max.x+3&&v.z>q.min.z-3&&v.z<q.max.z+3&&v.y>q.min.y-4&&v.y<q.max.y+4)nearby.push(b.proxy);}for(const b of airBlocks){const q=b.mesh.userData.worldBox;if(v.x>q.min.x-3&&v.x<q.max.x+3&&v.z>q.min.z-3&&v.z<q.max.z+3&&v.y>q.min.y-5&&v.y<q.max.y+4)nearby.push(b.mesh);}
}
function trace(o,d,far,walk=false,glassOnly=false,ceiling=false,accept=null){ray.set(o,d);ray.far=far;let best=null;for(const m of nearby){if(glassOnly&&!m.userData.glassCollider)continue;const b=m.userData.worldBox||m.geometry.boundingBox;if(!ray.ray.intersectBox(b,temp))continue;if(temp.distanceToSquared(o)>far*far&&!b.containsPoint(o))continue;
 if(!m.geometry.boundsTree){computeBoundsTree.call(m.geometry,{maxLeafTris:12,indirect:!!m.userData.glassCollider});}m.raycast=acceleratedRaycast;
 const hits=[];ray.firstHitOnly=!ceiling&&!accept;m.raycast(ray,hits);ray.firstHitOnly=true;for(const h of hits){const normal=m.userData.rotNormal?h.face.normal.clone().applyNormalMatrix(m.userData.rotNormal):h.face.normal;if((!accept||accept(h,normal))&&(!ceiling||Math.abs(normal.y)>.43)&&(!walk||normal.y>.40)&&(!best||h.distance<best.distance)){h.surfaceY=normal.y;h.surfaceNormal=normal;best=h;}}}
 return best;}
function placeBounceBubbles(){
 // First ones sit along the hotel jump line; optional bubbles continue between nearby airborne ruins.
 for(const [x,y,z,r] of [[3.1,39.8,-10.1,1.16],[17.2,34.9,-13.2,1.35],[-9.1,42.8,-22.9,1.2]])bounce.add(x*CITY_SCALE,y*CITY_SCALE,z*CITY_SCALE,r);
 const clear=(x,y,z)=>!roofs.some(({base,roof,size})=>{let a=(y-base[1])/Math.max(1,roof[1]-base[1]);if(a<0||a>1.035)return false;return Math.hypot(x-T.MathUtils.lerp(base[0],roof[0],a),z-T.MathUtils.lerp(base[2],roof[2],a))<Math.max(...size)*.65+1.6;});
 for(let i=0;i<airBlocks.length;i+=3){const a=airBlocks[i];if(a.w<5)continue;let next=null,best=23;
  for(const b of airBlocks){if(b===a||b.w<5||Math.abs(a.y-b.y)>10)continue;const d=Math.hypot(a.x-b.x,a.z-b.z);if(d>8&&d<best){best=d;next=b;}}
  if(!next)continue;const x=(a.x+next.x)*.5,z=(a.z+next.z)*.5,y=(a.y+next.y)*.5+1.7;
  if(clear(x,y,z)&&bounce.list.every(b=>b.home.distanceToSquared(temp.set(x,y,z))>8**2))bounce.add(x,y,z,1.12+(i%7)*.065);
 }
 // Chainable routes near roof edges, rather than points stranded in the sky.
 const tryAdd=(x,y,z,r)=>{if(y<3||!clear(x,y,z)||bounce.list.some(b=>b.home.distanceToSquared(temp.set(x,y,z))<7.5**2))return false;bounce.add(x,y,z,r);return true;};
 for(let i=0;i<roofs.length;i++){
  const a=roofs[i];if(a.name==='Разбитая гостиница')continue;
  const [x,y,z]=a.roof,edge=Math.max(...a.size)*.65;
  for(let k=0;k<2;k++)for(let j=0;j<8;j++){
   const angle=i*2.399963+k*2.7+j*Math.PI/4,reach=edge+3.5+k*1.5;
   if(tryAdd(x+Math.cos(angle)*reach,y+2.1-k*1.3,z+Math.sin(angle)*reach,1.18+((i+k)%5)*.14))break;
  }
 }
 for(let i=0;i<airBlocks.length;i+=2){const b=airBlocks[i];if(b.w<4)continue;
  const angle=i*2.399963,reach=Math.max(b.w,b.d)*.55+3.2;
  tryAdd(b.x+Math.cos(angle)*reach,b.y+1.8,b.z+Math.sin(angle)*reach,1.36+(i%5)*.09);
 }

}
function slabNear(p,extra=.13){return airBlocks.filter(b=>Math.hypot(p.x-b.x,p.z-b.z)<Math.hypot(b.w,b.d)*.55+1).filter(b=>{const c=Math.cos(b.g.rotation.y),s=Math.sin(b.g.rotation.y),x=p.x-b.x,z=p.z-b.z;return Math.abs(x*c-z*s)<b.w*.44+extra&&Math.abs(x*s+z*c)<b.d*.42+extra;});}
// Preserve the 1.5x baseline and two-second buildup; reduce ordinary walking alone by 25%.
const SPEED_MULTIPLIER=1.5, WALK_SPEED_FACTOR=0.75;
const WALK_SPEED=14.7*SPEED_MULTIPLIER*WALK_SPEED_FACTOR, RUN_SPEED=21.9*SPEED_MULTIPLIER, BUILDUP_TIME=2;
const WALK_START_SPEED=7.8*SPEED_MULTIPLIER*WALK_SPEED_FACTOR, RUN_START_SPEED=10.5*SPEED_MULTIPLIER;
const WALL_KICK_SPEED=13.4*SPEED_MULTIPLIER;
const BOUNCE_MIN_SPEED=9.8*SPEED_MULTIPLIER, BOUNCE_MAX_SPEED=15.6*SPEED_MULTIPLIER, BOUNCE_SPEED_GAIN=2.2*SPEED_MULTIPLIER;
let moveBuildup=0, bubbleRebound=null;
const WALL_LOW=-.025,WALL_HIGH=Math.cos(T.MathUtils.degToRad(48));
const worldUp=new T.Vector3(0,1,0), wallUp=new T.Vector3(0,1,0), wantedUp=new T.Vector3(), wallFrame=new T.Quaternion();
let airSpeed=WALK_SPEED,running=false,wallContact=null,wallCooldown=0,wallRoll=0,kickFX=0,kickTilt=0;
const wallBadge=$('#wall-mode'), wallProbe=new T.Vector3(), wallDir=new T.Vector3(), wallTangent=new T.Vector3(), wallFlat=new T.Vector3();
function reset(v=checkpoint){avatar.cancelLanding();bubbleRebound=null;moveBuildup=0;jump=false;pos.copy(v);pos.y+=.10;vel.set(0,0,0);ground=false;support=null;airSpeed=WALK_SPEED;running=false;wallContact=null;wallCooldown=0;wallRoll=0;kickFX=0;inspect(pos);}
function geometry(buffer){const dv=new DataView(buffer);if(dv.getUint32(0,true)!==0x4c425542)throw Error('Invalid city asset');let p=8;const n=dv.getUint32(4,true);
 for(let i=0;i<n;i++){let layer=dv.getUint8(p),wide=dv.getUint8(p+1),vc=dv.getUint32(p+4,true),ic=dv.getUint32(p+8,true);p+=12;const xyz=new Float32Array(vc*3);for(let f=0;f<xyz.length;f++,p+=2)xyz[f]=dv.getInt16(p,true)*CITY_SCALE/40;
  const color=new Uint8Array(buffer,p,vc*3).slice();p+=vc*3;const index=wide?new Uint32Array(ic):new Uint16Array(ic);for(let f=0;f<ic;f++,p+=wide?4:2)index[f]=wide?dv.getUint32(p,true):dv.getUint16(p,true);
  const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(xyz,3));g.setAttribute('color',new T.BufferAttribute(color,3,true));g.setIndex(new T.BufferAttribute(index,1));g.computeBoundingBox();g.computeBoundingSphere();const m=new T.Mesh(g,layers[layer]);if(layer===1){m.renderOrder=4;const depth=new T.Mesh(g,glassDepth);depth.renderOrder=3;m.add(depth);}m.userData.layer=layer;world.add(m);city.push(m);if(layer===1){const hitbox=new T.Mesh(g,glassCollision);hitbox.userData.glassCollider=true;hitbox.userData.layer=1;hitbox.updateMatrixWorld(true);colliders.push(hitbox);}else if(layer!==2&&layer!==4)colliders.push(m);
 }
}
async function unpack(model){const bytes=await model.arrayBuffer(),compressed=new Uint8Array(bytes,0,2);return compressed[0]===0x1f&&compressed[1]===0x8b?await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():bytes;}
async function getCity(){status.textContent='Загружаем город и интерьеры…';const [model,data,rooms,sky]=await Promise.all([fetch('./assets/flooded-city.bin.gz?v=trim-seams'),fetch('./assets/city-roofs.json?v=city125'),fetch('./assets/city-interiors.bin.gz?v=solid-stair-flights'),fetch('./assets/sky-blocks.json.gz?v=roof-lane')]);if(!model.ok||!data.ok||!rooms.ok||!sky.ok)throw Error('Город не загрузился');status.textContent='Собираем фасады, комнаты и маршруты…';await new Promise(r=>requestAnimationFrame(r));const [source,interior,roofData,skies]=await Promise.all([unpack(model),unpack(rooms),data.json(),unpack(sky)]);geometry(source);roomGeometry(interior);roofs=roofData.map(r=>({...r,roof:r.roof.map(v=>v*CITY_SCALE),base:r.base.map(v=>v*CITY_SCALE),size:r.size.map(v=>v*CITY_SCALE),spawn:r.spawn.map(p=>p.map(v=>v*CITY_SCALE))}));setShore(roofs);const skyData=JSON.parse(new TextDecoder().decode(skies));makeSky(skyData);placeBounceBubbles();bounce.list.forEach((b,i)=>b.id='bubble-'+i);
 const spawning=roofs.find(o=>o.name==='Разбитая гостиница');for(const a of roofs){inspect(vec(a.roof));let points=a.spawn.map(vec),chosen;
  if(a===spawning||a.name==='Соседний корпус'||a.name==='Сад над каналом'||a.name==='Квартал B'){
   for(const p of points){const hit=trace(origin.copy(p).add(new T.Vector3(0,1.65,0)),down,3,true);if(hit&&Math.abs(hit.point.y-p.y)<1){chosen=hit.point.clone();break;}}
  }
  a.safe=(chosen||points[0]).toArray();
 }
 start=vec(spawning.safe);checkpoint=start.clone();const next=roofs.find(a=>a.name==='Соседний корпус');const q=vec(next.roof).sub(start);spawnYaw=Math.atan2(-q.x,-q.z);yaw=spawnYaw;reset();editor.init();$('#edit-map').disabled=false;ready=true;$('#view-water').hidden=false;if(boot){boot.stage='ready';boot.clear();}play.disabled=false;play.textContent='Начать паркур →';status.textContent=`Персонаж: Shiota · ${bounce.list.length} пузырей для отскока`;
}
getCity().catch(e=>{console.error(e);status.textContent='Не удалось загрузить город.';boot?.error('Не удалось загрузить файлы города. Проверьте соединение и перезагрузите игру.');});
const mousePanel=$('#mouse-mode'),lockButton=$('#lock-mouse'),tabLink=$('#open-game');
let mode='menu', pendingLock=false, lockTimer=0, pointerId=null, lastPointer=null, edgeTurn=0;
const embedded=window.parent!==window;
let bubbleTool=false,lastPlacement=-Infinity,placedSerial=0;
const bubbleToggle=$('#bubble-tool'),bubbleFire=$('#bubble-fire'),bubbleAim=new T.Vector3(),bubbleEye=new T.Vector3(),bubbleProbe=new T.Vector3();
function updateBubbleTool(){bubbleToggle.hidden=!active;bubbleToggle.setAttribute('aria-pressed',String(bubbleTool));bubbleFire.hidden=!active||!bubbleTool;document.body.classList.toggle('bubble-equipped',active&&bubbleTool);}
function toggleBubbleTool(){if(!active||avatar.landingLocked)return;bubbleTool=!bubbleTool;updateBubbleTool();}
function placeBubble(){
 if(!active||avatar.landingLocked||!bubbleTool||clock-lastPlacement<.4)return;
 camera.getWorldDirection(bubbleAim);bubbleEye.copy(pos).addScaledVector(wallUp,1.64);
 const radius=.95;inspect(pos);
 const hit=trace(bubbleEye,bubbleAim,3.15),reach=Math.min(1.85,hit?hit.distance-radius-.16:1.85);
 bubbleProbe.copy(bubbleEye).addScaledVector(bubbleAim,reach);
 if(reach<1.4||bubbleProbe.y<radius+.15){alertText('Наведи пузырёмет на свободное место',1.1);return;}
 const overlaps=bounce.list.filter(b=>b.popAt===undefined&&b.home.distanceToSquared(bubbleProbe)<(b.r+radius)**2);
 const merge=overlaps.find(b=>b.playerPlaced&&!b.spring&&b.r<2.65);
 if(merge){const size=Math.min(2.7,Math.cbrt(merge.r**3+radius**3));
  const candidate=merge.home.clone().lerp(bubbleProbe,radius**3/(merge.r**3+radius**3));
  if(candidate.y<size+.15){alertText('Для большого пузыря нужно больше места',1.15);return;}
  merge.home.copy(candidate);merge.r=size;merge.mergeAt=clock;merge.armedAt=clock+.1;lastPlacement=clock;alertText('Пузыри слились',1);return;
 }
 if(overlaps.length){alertText('Здесь уже есть пузырь',1.15);return;}
 const placed=bounce.list.filter(b=>b.playerPlaced);if(placed.length>=24){const oldest=placed[0];world.remove(oldest.mesh);bounce.list.splice(bounce.list.indexOf(oldest),1);}
 const b=bounce.add(bubbleProbe.x,bubbleProbe.y,bubbleProbe.z,radius);b.playerPlaced=true;b.armedAt=clock+.10;b.id='placed-bubble-'+(++placedSerial);lastPlacement=clock;
 alertText('Пузырь установлен',.75);
}
bubbleToggle.onclick=toggleBubbleTool;bubbleFire.onclick=placeBubble;
let thirdPerson=true;
const cameraToggle=$('#camera-toggle');
function toggleCamera(){if(!active||avatar.landingLocked)return;thirdPerson=!thirdPerson;cameraToggle.textContent=`Вид: ${thirdPerson?'3-е':'1-е'} лицо · V`;}
cameraToggle.onclick=toggleCamera;
function updateMouseUI(){
 cameraToggle.hidden=!active;updateBubbleTool();
 mousePanel.hidden=!active||touch||mode==='locked';tabLink.hidden=!embedded;
 canvas.classList.toggle('mouse-look',active&&(mode==='free'||mode==='locked'));
}
function enter(next){
 if(!active){camera.far=904;world.fog.near=touch?290:450;world.fog.far=touch?396:620;camera.updateProjectionMatrix();active=true;menu.hidden=true;keys.clear();}
 mode=next;lastPointer=null;edgeTurn=0;updateMouseUI();canvas.focus({preventScroll:true});
}
function pause(){
 pendingLock=false;clearTimeout(lockTimer);active=false;jump=false;mode='menu';pointerId=null;lastPointer=null;edgeTurn=0;
 camera.far=2500;world.fog.near=630;world.fog.far=1280;camera.updateProjectionMatrix();menu.hidden=false;keys.clear();play.textContent='Продолжить →';updateMouseUI();
 if(document.pointerLockElement===canvas)document.exitPointerLock?.();
}
function freeLook(){
 if(!pendingLock)return;pendingLock=false;clearTimeout(lockTimer);
 if(active){mode='free';lastPointer=null;edgeTurn=0;updateMouseUI();alertText('Свободный обзор: двигай мышью над игрой. Esc — пауза.',5);}
}
function lockMouse(){
 if(!ready||touch||pendingLock||avatar.landingLocked||document.pointerLockElement===canvas)return;
 if(!active)enter('free');
 pendingLock=true;lockTimer=setTimeout(freeLook,1200);
 try{
  if(typeof canvas.requestPointerLock!=='function'){freeLook();return;}
  const result=canvas.requestPointerLock();
  result?.catch?.(freeLook);
 }catch{freeLook();}
}
play.onclick=()=>{if(!ready)return;enter(touch?'touch':'free');if(clock===0)alertText(avatar.ready?'Прыгай в большой переливающийся пузырь, чтобы отскочить.':'Загружаем модель Shiota…',avatar.ready?7:3);if(!touch)lockMouse();};lockButton.onclick=lockMouse;
document.addEventListener('pointerlockchange',()=>{
 if(document.pointerLockElement===canvas){pendingLock=false;clearTimeout(lockTimer);if(active)enter('locked');else document.exitPointerLock?.();}
 else if(mode==='locked')pause();
});
document.addEventListener('pointerlockerror',freeLook);
function look(dx,dy){if(avatar.landingLocked)return;yaw-=dx*.00265;pitch=T.MathUtils.clamp(pitch-dy*.00265,-1.4,1.4);}
document.addEventListener('mousemove',e=>{if(active&&mode==='locked')look(e.movementX,e.movementY);});
canvas.onpointerdown=e=>{
 if(active&&bubbleTool&&mode==='locked'&&e.button===0){placeBubble();return;}
 if(!active||mode==='locked'||e.button!==0)return;lastPointer=[e.clientX,e.clientY];pointerId=e.pointerId;
 try{canvas.setPointerCapture(pointerId);}catch{}
};
canvas.onpointermove=e=>{
 if(!active||mode==='locked'||(mode==='touch'&&e.pointerId!==pointerId))return;
 if(lastPointer){const [x,y]=lastPointer,mul=mode==='touch'?2:1;look(T.MathUtils.clamp(e.clientX-x,-105,105)*mul,T.MathUtils.clamp(e.clientY-y,-105,105)*mul);}
 lastPointer=[e.clientX,e.clientY];
 if(mode==='free'&&pointerId===null&&e.pointerType==='mouse'){
  const rect=canvas.getBoundingClientRect(),x=e.clientX-rect.left,zone=Math.min(36,rect.width*.05);
  edgeTurn=x<zone?-(1-x/zone):x>rect.width-zone?(x-rect.width+zone)/zone:0;
 }
};
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(pointerId===e.pointerId){pointerId=null;lastPointer=null;edgeTurn=0;}};
canvas.onpointerleave=()=>{if(pointerId===null){lastPointer=null;edgeTurn=0;}};
updateMouseUI();
function key(k){if(!active||(avatar.landingLocked&&k!=='KeyR'))return;keys.add(k);if(k==='Space')jump=true;if(k==='KeyR'){reset();alertText('Вернулся к последней безопасной точке');}}
function openGlassExit(){
 const eye=new T.Vector3().copy(pos).addScaledVector(wallUp,1.45),aim=camera.getWorldDirection(new T.Vector3());
 inspect(pos);const hit=trace(eye,aim,3);
 if(hit?.object.userData.glassCollider)stressGlass(hit,true);else alertText('Наведи прицел на стекло рядом с тобой',1.1);
}
window.onkeydown=e=>{if(e.ctrlKey||e.metaKey||e.altKey)return;if(active&&e.code==='Escape'){e.preventDefault();pause();return;}if(active&&avatar.landingLocked&&e.code!=='KeyR'){if(e.code==='Space'||e.code.startsWith('Arrow'))e.preventDefault();return;}if(active&&e.code==='KeyX'&&!e.repeat){openGlassExit();return;}if(active&&e.code==='KeyG'&&!e.repeat){toggleBubbleTool();return;}if(active&&e.code==='KeyE'&&!e.repeat&&bubbleTool){placeBubble();return;}if(active&&e.code==='KeyV'&&!e.repeat){e.preventDefault();toggleCamera();return;}if(active&&e.code==='KeyF'&&!e.repeat){lockMouse();return;}if(active&&(e.code==='Space'||e.code.startsWith('Arrow')))e.preventDefault();if(!e.repeat)key(e.code);};window.onkeyup=e=>keys.delete(e.code);window.onblur=()=>{keys.clear();jump=false;lastPointer=null;edgeTurn=0;};
for(const b of document.querySelectorAll('[data-key]')){b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);key(b.dataset.key);};b.onpointerup=b.onpointercancel=()=>keys.delete(b.dataset.key);}
function resize(){renderer.setSize(innerWidth,innerHeight,false);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();}addEventListener('resize',resize);resize();
function findWall(){
 const owns=wallContact?.n;const probes=owns?[[ -owns.x,-owns.z ],[wish.x,wish.z],[-wish.z,wish.x],[wish.z,-wish.x]]:[[wish.x,wish.z],[-wish.z,wish.x],[wish.z,-wish.x]];
 let best=null,value=-Infinity;
 for(const [x,z] of probes){wallDir.set(x,0,z).normalize();
  for(const h of [.46,1.0]){wallProbe.set(pos.x,pos.y+h,pos.z);const hit=trace(wallProbe,wallDir,1.22);if(!hit||hit.object.userData.movingSlab||hit.object.userData.interior||hit.object.userData.layer===3)continue;
   const n=hit.surfaceNormal.clone();if(n.dot(wallDir)>0)n.negate();if(n.y<WALL_LOW||n.y>WALL_HIGH)continue;
   const foot=n.dot(pos)-n.dot(hit.point);if(foot<-.24||foot>(owns?.96:.61))continue;
   const outward=(wish.x*n.x+wish.z*n.z)/Math.hypot(n.x,n.z);if(outward>.24)continue;
   if(owns&&owns.dot(n)<.76)continue;
   const rank=-Math.abs(foot-.28)-hit.distance*.15+(owns?.dot(n)||0)*.3;if(rank>value){value=rank;best={n,plane:n.dot(hit.point),time:clock,hit};}
  }
  if(best&&owns)return best;
 }
 return best;
}
const shards=[], pendingGlass=new Map(), repairingGlass=[];
const GLASS_ASSEMBLY_MS=1400;
const repairMats=[0xa5eff9,0xb9d9ff,0xd5f9fa].map(color=>new T.MeshBasicMaterial({color,transparent:true,opacity:.49,side:T.DoubleSide,depthWrite:false}));
function assembleGlass(entry){
 const pieces=[],point=new T.Vector3();
 for(const [i,b,c] of entry.faces){
  const tri=[entry.idx.getX(i),b,c].map(k=>new T.Vector3().fromBufferAttribute(entry.positions,k));
  const center=point.copy(tri[0]).add(tri[1]).add(tri[2]).divideScalar(3).clone();
  for(let j=0;j<3;j++){
   const a=tri[j],b=tri[(j+1)%3],mid=a.clone().lerp(b,.5);
   for(const [u,v] of [[a,mid],[mid,b]]){
    const target=u.clone().add(v).add(center).divideScalar(3),verts=[u,v,center].flatMap(p=>p.clone().sub(target).toArray());
    const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));
    const k=pieces.length,mesh=new T.Mesh(geo,repairMats[k%3]);mesh.renderOrder=5;world.add(mesh);
    const angle=k*2.39996,spread=.45+(k%5)*.14;
    const offset=new T.Vector3(Math.cos(angle)*spread,.35+Math.sin(angle)*spread,Math.sin(angle*.86)*spread);
    pieces.push({mesh,target,offset,angle,lag:(k%6)*.038});
   }
  }
 }return pieces;
}
function restoreGlass(now){
 for(let i=repairingGlass.length-1;i>=0;i--){
  const entry=repairingGlass[i],left=entry.at-now;
  if(left<=0){
   for(const p of entry.pieces||[]){world.remove(p.mesh);p.mesh.geometry.dispose();}
   const {idx,faces}=entry;for(const [j,b,c] of faces){idx.setX(j+1,b);idx.setX(j+2,c);}idx.needsUpdate=true;repairingGlass.splice(i,1);continue;
  }
  if(left>GLASS_ASSEMBLY_MS||camera.position.distanceToSquared(entry.center)>105**2)continue;
  entry.pieces??=assembleGlass(entry);
  const progress=1-left/GLASS_ASSEMBLY_MS;
  for(const {mesh,target,offset,angle,lag} of entry.pieces){
   const t=T.MathUtils.clamp((progress-lag)/(1-lag),0,1),ease=t*t*(3-2*t),remain=1-ease,arc=Math.sin(Math.PI*t)*.21;
   mesh.position.copy(target).addScaledVector(offset,remain);mesh.position.y+=arc;
   mesh.rotation.set(Math.sin(angle)*2.5*remain,angle*.8*remain,Math.cos(angle)*2.2*remain);mesh.scale.setScalar(.38+.62*ease);
  }
 }
}
function stressGlass(hit,showHint=false){
 if(!hit?.object.userData.glassCollider)return;
 let faces=pendingGlass.get(hit.object);if(!faces)pendingGlass.set(hit.object,faces=new Map());
 if(!faces.has(hit.faceIndex)){faces.set(hit.faceIndex,{hit,at:clock+.7});if(showHint)alertText('Стекло трескается — проход сейчас откроется',1.2); }
}
function updateGlass(){for(const [obj,faces] of pendingGlass){for(const [face,entry] of faces)if(clock>=entry.at){shatterGlass(entry.hit);faces.delete(face);}if(!faces.size)pendingGlass.delete(obj);}}

const shardGeo=new T.BufferGeometry();shardGeo.setAttribute('position',new T.Float32BufferAttribute([-.19,-.12,0,.22,-.07,0,-.08,.29,0],3));
const shardMat=new T.MeshBasicMaterial({color:0xaee5e9,side:T.DoubleSide,transparent:true,opacity:.68,depthWrite:false});
function shatterGlass(hit){
 if(!hit?.object.userData.glassCollider)return false;
 const g=hit.object.geometry,idx=g.index,face=hit.faceIndex;if(!Number.isInteger(face))return false;
 const base=face*3,a=[idx.getX(base),idx.getX(base+1),idx.getX(base+2)];if(a[0]===a[1]&&a[1]===a[2])return false;
 const faces=[[base,a[1],a[2]]];
 for(const j of [base-3,base+3]){if(j<0||j+2>=idx.count)continue;const b=[idx.getX(j),idx.getX(j+1),idx.getX(j+2)];if(new Set(b.filter(v=>a.includes(v))).size===2){faces.push([j,b[1],b[2]]);idx.setX(j+1,b[0]);idx.setX(j+2,b[0]);break;}}
 idx.setX(base+1,a[0]);idx.setX(base+2,a[0]);idx.needsUpdate=true;repairingGlass.push({idx,faces,positions:g.attributes.position,center:hit.point.clone(),at:performance.now()+30000});
 for(let i=0;i<13&&shards.length<120;i++){
  const mesh=new T.Mesh(shardGeo,shardMat);mesh.position.copy(hit.point);mesh.rotation.set(Math.random()*6,Math.random()*6,Math.random()*6);mesh.scale.setScalar(.35+Math.random()*.85);world.add(mesh);
  shards.push({mesh,velocity:new T.Vector3((Math.random()-.5)*7,Math.random()*5,(Math.random()-.5)*7),life:.7+Math.random()*.65});
 }return true;
}
function updateShards(dt){for(let i=shards.length-1;i>=0;i--){const s=shards[i];s.life-=dt;if(s.life<=0){world.remove(s.mesh);shards.splice(i,1);continue;}s.velocity.y-=13*dt;s.mesh.position.addScaledVector(s.velocity,dt);s.mesh.rotation.x+=dt*6;s.mesh.rotation.y+=dt*4;}}
// Sweep the player's width against the exact pane mesh (without filling broken openings).
function hitsBody(dir,dist,canBreak){for(const h of [.23,.86,1.51])for(const side of [-.21,0,.21]){
 wallProbe.set(pos.x-dir.z*side,pos.y+h,pos.z+dir.x*side);
 const hit=trace(wallProbe,dir,dist+.25);if(hit&&Math.abs(hit.surfaceY)<.67){if(canBreak)stressGlass(hit,true);return true;}
 }return false;}
function kickSurface(){
 const dirs=[wish];for(let i=0;i<8;i++)dirs.push(new T.Vector3(Math.cos(i*Math.PI/4),0,Math.sin(i*Math.PI/4)));let best=null;
 for(const d of dirs){if(d.lengthSq()<.05)continue;for(const h of [.48,1.18]){
  wallProbe.set(pos.x,pos.y+h,pos.z);const hit=trace(wallProbe,d,1.12);if(!hit||Math.abs(hit.surfaceY)>.67)continue;
  const n=hit.surfaceNormal.clone().multiplyScalar(hit.surfaceNormal.dot(d)>0?-1:1);const candidate={distance:hit.distance,n,plane:n.dot(hit.point),hit};if((!best||hit.distance<best.distance))best=candidate;
 }}return best;
}
function kickWall(w){stressGlass(w.hit);const n=w.n;wallFlat.set(n.x,0,n.z).normalize();const normalSpeed=vel.dot(wallFlat);wallTangent.copy(vel).addScaledVector(wallFlat,-normalSpeed).multiplyScalar(.6).addScaledVector(wallFlat,WALL_KICK_SPEED);vel.set(wallTangent.x,13.1,wallTangent.z);kickFX=.36;kickTilt=T.MathUtils.clamp(r.dot(wallFlat),-1,1)*.095;wallContact=null;wallCooldown=.5;airSpeed=RUN_SPEED;ground=false;support=null;jump=false;alertText('Прыжок от стены',.85);}
const headRay=new T.Vector3(),headMove=new T.Vector3();
function headClearance(dx,dy,dz){
 if(dy<=0)return 1;
 headMove.set(dx,dy,dz);const length=headMove.length();headMove.divideScalar(length);let fraction=1;
 for(const [x,z] of [[0,0],[-.23,0],[.23,0],[0,-.23],[0,.23]]){
  headRay.set(pos.x+x,pos.y+1.55,pos.z+z);
  const hit=trace(headRay,headMove,length+.07/headMove.y,false,false,true);
  if(hit)fraction=Math.min(fraction,Math.max(0,(hit.distance-.07/headMove.y)/length));
 }return fraction;
}
function physics(dt){
 updateShards(dt);let remaining=dt;
 while(remaining>1e-6){const step=Math.min(remaining,1/120,.11/(Math.max(RUN_SPEED,vel.length())+2));physicsStep(step);remaining-=step;}
}
function physicsStep(dt){clock+=dt;updateGlass();kickFX=Math.max(0,kickFX-dt);trailStart.copy(pos);drift(clock);wallCooldown=Math.max(0,wallCooldown-dt);
 if(avatar.landingLocked){jump=false;wish.set(0,0,0);vel.set(0,0,0);running=false;wallContact=null;return;}
 f.set(-Math.sin(yaw),0,-Math.cos(yaw));r.set(Math.cos(yaw),0,-Math.sin(yaw));wish.set(0,0,0);
 if(keys.has('KeyW')||keys.has('ArrowUp'))wish.add(f);if(keys.has('KeyS')||keys.has('ArrowDown'))wish.sub(f);if(keys.has('KeyA')||keys.has('ArrowLeft'))wish.sub(r);if(keys.has('KeyD')||keys.has('ArrowRight'))wish.add(r);wish.normalize();
 const runHeld=keys.has('ShiftLeft')||keys.has('ShiftRight');
 if(wish.lengthSq()<.1)moveBuildup=Math.max(0,moveBuildup-dt*1.8);
 else if(ground||wallContact){
  const advancing=wallContact?vel.length()>.65:vel.x*wish.x+vel.z*wish.z>.65;
  moveBuildup=T.MathUtils.clamp(moveBuildup+(advancing?dt/BUILDUP_TIME:-dt*1.8),0,1);
 }
 const pace=T.MathUtils.smoothstep(moveBuildup,0,1);
 inspect(pos);
 if(bubbleRebound){const q=bubbleRebound,u=T.MathUtils.clamp((clock-q.start)/q.duration,0,1);jump=false;
  const dip=q.sink*Math.sin(Math.PI*u);pos.y=q.y-dip;
  if(u<1)return;
  vel.set(q.x,q.up,q.z);airSpeed=Math.hypot(q.x,q.z);wallCooldown=.20;bubbleRebound=null;alertText('Пузырь катапультировал тебя!',1.35);return;
 }
 if(runHeld&&wish.lengthSq()>.1&&wallCooldown===0){const found=findWall();if(found&&!(ground&&!jump&&found.hit.object.userData.glassCollider)){if(wallContact&&wallContact.n.dot(found.n)>.995&&Math.abs(found.plane-wallContact.plane)<.045){found.n=wallContact.n;found.plane=wallContact.plane;}wallContact=found;}else if(!wallContact||clock-wallContact.time>.20||wish.dot(wallContact.n)>.23)wallContact=null;}else wallContact=null;
 if(jump&&wallCooldown===0){const w=wallContact||(!ground?kickSurface():null);if(w)kickWall(w);}
 if(wallContact){stressGlass(wallContact.hit);}
 if(wallContact){
  const {n,plane}=wallContact;wallFrame.setFromUnitVectors(worldUp,n);wallTangent.copy(wish).applyQuaternion(wallFrame);
  if(wallTangent.lengthSq()>.0001)wallTangent.normalize().multiplyScalar(T.MathUtils.lerp(RUN_START_SPEED,RUN_SPEED,pace));
  vel.x=T.MathUtils.damp(vel.x,wallTangent.x,19,dt);vel.z=T.MathUtils.damp(vel.z,wallTangent.z,19,dt);vel.y=T.MathUtils.damp(vel.y,wallTangent.y,19,dt);
  vel.addScaledVector(n,-vel.dot(n));
  // Approximate a smooth local facade from nearby samples in a one-metre disk.
  wallFlat.set(n.x,0,n.z).normalize();const ahead=wallTangent.clone().normalize(),side=new T.Vector3().crossVectors(n,ahead).normalize();
  const inward=n.clone().negate(),samples=[];
  for(const [a,b] of [[0,0],[.5,0],[.95,0],[-.55,0],[0,.75],[0,-.75],[.68,.48],[.68,-.48]]){
   origin.copy(pos).addScaledVector(ahead,a).addScaledVector(side,b).addScaledVector(n,1.1);
   const h=trace(origin,inward,2.15);
   if(!h||h.object.userData.interior||h.object.userData.layer===3||h.object.userData.movingSlab||Math.abs(h.surfaceNormal.dot(n))<.96)continue;
   const p=n.dot(h.point);if(Math.abs(p-plane)<=1)samples.push(p);
  }
  samples.sort((a,b)=>a-b);const basePlane=samples.length?samples[Math.floor((samples.length-1)*.35)]:plane;
  const average=samples.length?samples.reduce((a,b)=>a+b,0)/samples.length:plane;
  const envelope=Math.min(basePlane+.74,Math.max(average,samples.at(-1)??plane));
  const fix=T.MathUtils.clamp((.29-(n.dot(pos)-envelope))/Math.hypot(n.x,n.z),-5*dt,16*dt);
  const dx=vel.x*dt+wallFlat.x*fix,dy=vel.y*dt,dz=vel.z*dt+wallFlat.z*fix;
  let clear=1;const length=Math.hypot(dx,dy,dz);
  if(length>1e-5){direction.set(dx,dy,dz).multiplyScalar(1/length);
   const solid=(hit)=>{const d=hit.object.userData;return d.interior||d.layer===3||d.movingSlab||n.dot(hit.point)>envelope+.075;};
   // During a wall run the body extends along the wall normal, not world Y.
   for(const [h,w] of [[.08,0],[.38,.21],[.38,-.21],[.85,0],[1.55,0]]){
    origin.copy(pos).addScaledVector(n,h).addScaledVector(side,w);const hit=trace(origin,direction,length+.09,false,false,false,solid);
    if(hit)clear=Math.min(clear,Math.max(0,(hit.distance-.09)/length));
   }
  }
  pos.x+=dx*clear;pos.y+=dy*clear;pos.z+=dz*clear;
  if(clear<1){vel.set(0,0,0);wallContact=null;wallCooldown=.10;}
  ground=false;running=true;support=null;airSpeed=RUN_SPEED;jump=false;
 }else{
  running=ground&&runHeld&&wish.lengthSq()>0;
  if(ground)airSpeed=T.MathUtils.clamp(Math.hypot(vel.x,vel.z),WALK_START_SPEED,RUN_SPEED);
  if(jump&&ground){vel.y=16.2;ground=false;support=null;}jump=false;
  const speed=ground?T.MathUtils.lerp(running?RUN_START_SPEED:WALK_START_SPEED,running?RUN_SPEED:WALK_SPEED,pace):airSpeed;
  if(ground||kickFX<.17){vel.x=T.MathUtils.damp(vel.x,wish.x*speed,ground?16:wallCooldown>0?1.2:3.6,dt);vel.z=T.MathUtils.damp(vel.z,wish.z*speed,ground?16:wallCooldown>0?1.2:3.6,dt);}
  for(let axis of ['x','z']){let d=vel[axis]*dt;if(Math.abs(d)<.0001)continue;direction.set(axis==='x'?Math.sign(d):0,0,axis==='z'?Math.sign(d):0);let stop=false;
   for(const h of [.40,1.36]){origin.set(pos.x,pos.y+h,pos.z);const hit=trace(origin,direction,Math.abs(d)+.29);if(hit&&Math.abs(hit.surfaceY)<.67){if(runHeld&&wish.dot(direction)>.2)stressGlass(hit,true);stop=true;break;}}
   if(!stop&&hitsBody(direction,Math.abs(d),runHeld&&wish.dot(direction)>.2))stop=true;
   if(!stop)pos[axis]+=d;else vel[axis]=0;
  }
  const oldY=pos.y;vel.y-=20*dt;const rise=vel.y*dt;const clear=headClearance(0,rise,0);pos.y+=rise*clear;if(clear<1){vel.y=0;}ground=false;support=null;
  if(rise<=0){origin.set(pos.x,oldY+.32,pos.z);const hit=trace(origin,down,Math.max(.34,oldY-pos.y+.49),true);let sy=hit?.point.y??-999;support=hit?.object.userData.movingSlab||null;
   for(const b of slabNear(pos))if(b.y>sy+.014&&b.y>=pos.y-.15&&b.y<=oldY+.31){support=b;sy=b.y;}
   if(sy>-999){pos.y=sy;vel.y=0;ground=true;if(!support&&sy>4&&pos.distanceToSquared(checkpoint)>64)checkpoint.copy(pos);}
  }
 }
 if(!ground&&!wallContact){const orb=bounce.contact(trailStart,pos,clock);if(orb){
  bounceDir.set(vel.x,0,vel.z);if(wish.lengthSq()>.1)bounceDir.copy(wish);else if(bounceDir.lengthSq()<.75)bounceDir.copy(f);bounceDir.normalize();
  const push=Math.min(BOUNCE_MAX_SPEED,Math.max(BOUNCE_MIN_SPEED,Math.hypot(vel.x,vel.z)+BOUNCE_SPEED_GAIN)),x=bounceDir.x*push,z=bounceDir.z*push;
  const fall=Math.max(0,-vel.y),fromAbove=trailStart.y+.76>=orb.center.y+orb.r*.32;
  if(fromAbove&&fall>=12){
   const energy=T.MathUtils.smoothstep(fall,12,38),depth=.26+.52*energy,duration=.17+.13*energy;
   orb.spring={start:clock,duration,depth};bubbleRebound={x,z,up:Math.min(38,17+fall*.52+orb.r*.85),start:clock,duration,y:pos.y,sink:Math.min(orb.r*depth*.63,Math.max(0,pos.y-.35))};
   vel.set(0,0,0);support=null;ground=false;alertText('Пузырь прогибается…',duration+.1);
  }else{
   vel.set(x,14.9,z);airSpeed=push;support=null;wallCooldown=.20;
   if(orb.playerPlaced)orb.popAt=clock;
   alertText(orb.playerPlaced?'Пузырь лопнул — отскок!':'Отскок от пузыря!',1.3);
  }

 }}
 if(pos.y<-.08||Math.abs(pos.x)>1300||Math.abs(pos.z)>1300){reset();alertText('Ты упал в воду. Возврат к последней крыше.');}
 if(clock>noticeUntil)hud.textContent='';
}
if(location.search.includes('debug=1'))window.cityDebug=()=>({p:pos.toArray(),ground,active,mode,yaw,pitch,clock,wallRun:!!wallContact,skyBlocks:airBlocks.length,bounceBubbles:bounce.list.length,avatarReady:avatar.ready,thirdPerson,interiorBatches:interiorRender.length,nearRooms:interiorRender.filter(o=>o.ins.visible).length,roofs:roofs?.length,triangles:renderer.info.render.triangles});
let waterView=false;const waterButton=$('#view-water');waterButton.onclick=()=>{waterView=!waterView;waterButton.textContent=waterView?'Вернуться к панораме':'Посмотреть воду вблизи';};
const avatar=createAvatar(world), cameraBack=new T.Vector3();
const multiplayerStatus=$('#multiplayer-status');
const multiplayer=createMultiplayer(world,createAvatar,(text,connected=false)=>{multiplayerStatus.textContent=text;multiplayerStatus.dataset.connected=String(connected);});
let wallCameraUntil=0;
let last=performance.now();function tick(t){requestAnimationFrame(tick);restoreGlass(t);const elapsed=t-last;let dt=Math.min(.034,elapsed*.001);last=t;
 if(!ready||contextLost||visualFailed)return;
 if(active&&elapsed>51){slowFrames++;if(slowFrames>32&&quality>.7){quality=Math.max(.68,quality-.15);renderer.setPixelRatio(quality);slowFrames=0;}}else slowFrames=Math.max(0,slowFrames-1);if(active&&ready){if(mode==='free'&&edgeTurn)look(edgeTurn*dt*490,0);physics(dt);}ocean.material.uniforms.time.value=t*.001;
 const fov=T.MathUtils.damp(camera.fov,(active&&(running||(!ground&&airSpeed>WALK_SPEED+.9))?76:72)+(active?13*kickFX:0),11,dt);if(Math.abs(camera.fov-fov)>.005){camera.fov=fov;camera.updateProjectionMatrix();}
 wallRoll=T.MathUtils.damp(wallRoll,active?(wallContact?r.dot(wallContact.n)*.105:0)+kickTilt*kickFX/.36:0,9,dt);wallBadge.hidden=!active||!wallContact;
 if(active&&ready){if(wallContact){wantedUp.copy(wallContact.n);wallCameraUntil=clock+.16;}else if(clock>=wallCameraUntil)wantedUp.copy(worldUp);wallUp.lerp(wantedUp,1-Math.exp(-9*dt)).normalize();wallFrame.setFromUnitVectors(worldUp,wallUp);camera.position.copy(pos).addScaledVector(wallUp,1.64);camera.rotation.order='YXZ';camera.rotation.set(pitch,yaw,0);camera.quaternion.premultiply(wallFrame);
  if(thirdPerson){cameraBack.set(0,0,1).applyQuaternion(camera.quaternion);const hit=trace(camera.position,cameraBack,4.5);camera.position.addScaledVector(cameraBack,hit?Math.max(.20,hit.distance-.20):4.5);}
 }
 else if(editor.openNow){editor.update();}
 else if(waterView){camera.position.set(-24,2.1,60);camera.lookAt(4,.2,3);}
 else{const k=ready?Math.sin(t*.00014):0;camera.position.set((174+k*12)*2.5,151*2.5,(138-k*8)*2.5);camera.lookAt(-2.5,117.5,-292.5);}
 avatar.update({active:active&&ready&&thirdPerson,pos,frame:wallFrame,wish,yaw,velocity:vel,ground,onWall:!!wallContact,kick:kickFX,sprinting:running,dt});
 multiplayer.update(dt,{active:active&&ready,pos,frame:wallFrame,wish,yaw,velocity:vel,ground,onWall:!!wallContact,kick:kickFX,sprinting:running});
 if(avatar.landingLocked){edgeTurn=0;lastPointer=null;}
 if(ready){if(!active&&!editor.openNow&&clock===0)drift(t*.00032);const radius=touch?396:620;for(const m of city){const d=m.geometry.boundingBox.distanceToPoint(camera.position),l=m.userData.layer;m.visible=l===3?(active&&d<164):!active||d<radius;}for(const o of interiorRender)o.ins.visible=active&&o.bound.distanceToPoint(camera.position)<(touch?110:166);for(const b of airBlocks)b.mesh.visible=b.mesh.position.distanceToSquared(camera.position)<(active?(touch?428:710)**2:1300**2);}
 try{
  if(!editor.openNow)bounce.update(active?clock:t*.001,camera.position);else for(const b of bounce.list)b.mesh.visible=true;
  glassSurface.uniforms.cityFogNear.value=world.fog.near;
  glassSurface.uniforms.cityFogFar.value=world.fog.far;
  sky.position.copy(camera.position);
  if(!editor.openNow)reflectScene(renderer,camera,t,lite||quality<.85);
  renderer.render(world,camera);
  if(!drawn){drawn=true;document.documentElement.classList.add('game-drawn');}
 }catch(err){visualFailed=true;document.documentElement.classList.remove('game-drawn');console.error(err);boot?.error('3D-сцена не отрисовалась. Перезагрузите игру; откройте её в отдельной вкладке, если сбой повторяется.');}

}requestAnimationFrame(tick);
