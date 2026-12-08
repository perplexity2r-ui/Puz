import * as T from '../three.js';
export const atmosphere=`
const vec3 sunDir=vec3(-.73,.28,.623);
vec3 skyColor(vec3 v){
 float y=max(v.y,0.); float d=max(dot(v,sunDir),0.);
 vec3 c=mix(vec3(.84,.48,.31),vec3(.064,.19,.37),pow(y,.40));
 c+=vec3(.81,.29,.085)*pow(d,5.)*(1.-y*.48);
 c+=vec3(2.65,.93,.24)*pow(d,49.);
 c+=vec3(8.,5.4,2.7)*smoothstep(.99969,.99984,d);
 return c;
}`;
// Wave coefficients from the supplied WebGL demo, shared by displacement and shading.
const waveField=`
vec3 component(vec2 p,float t,vec2 d,float amp,float k,float speed){
 float phase=dot(p,d)*k+t*speed;
 return vec3(amp*sin(phase),amp*k*cos(phase)*d);
}
vec3 swells(vec2 p,float t){
 return component(p,t,vec2(.91,.41),.24,.95,.82)
  +component(p,t,vec2(-.48,.88),.14,1.75,1.18)
  +component(p,t,vec2(.28,-.96),.085,3.10,1.62);
}
vec3 ripples(vec2 p,float t){
 return component(p,t,vec2(-.96,-.28),.052,5.30,2.08)
  +component(p,t,vec2(.72,.69),.030,8.20,2.62)
  +component(p,t,vec2(-.32,.95),.018,12.5,3.10)
  +component(p,t,vec2(.99,-.14),.010,18.0,3.75);
}`;
function oceanGrid(){
 const g=new T.PlaneGeometry(2,2,180,180),p=g.attributes.position;
 const stretch=x=>Math.sign(x)*(Math.abs(x)*31+2270*Math.pow(Math.max(0,(Math.abs(x)-.66)/.34),4));
 for(let i=0;i<p.count;i++)p.setXYZ(i,stretch(p.getX(i)),stretch(p.getY(i)),0);
 return g;
}
const finish=`
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;
export function lighting(world){
 const sky=new T.Mesh(new T.SphereGeometry(1,32,20),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,vertexShader:`varying vec3 dir;void main(){dir=position;vec4 p=projectionMatrix*modelViewMatrix*vec4(position,1.);gl_Position=p.xyww;}`,fragmentShader:`varying vec3 dir;${atmosphere}
 void main(){gl_FragColor=vec4(skyColor(normalize(dir)),1.);${finish}}`}));sky.scale.setScalar(500);sky.frustumCulled=false;sky.renderOrder=-100;world.add(sky);
 const reflection=new T.WebGLRenderTarget(640,360,{depthBuffer:true});reflection.texture.colorSpace=T.LinearSRGBColorSpace;
 const mirror=new T.PerspectiveCamera(), project=new T.Matrix4(), clip=new T.Plane(), cp=new T.Vector4(), q=new T.Vector4(), forward=new T.Vector3(), up=new T.Vector3(), mat3=new T.Matrix3();
 const shoreCanvas=document.createElement('canvas');shoreCanvas.width=shoreCanvas.height=1024;
 const shoreTexture=new T.CanvasTexture(shoreCanvas);shoreTexture.colorSpace=T.NoColorSpace;
 function setShore(buildings){
  const ctx=shoreCanvas.getContext('2d');ctx.fillStyle='#000';ctx.fillRect(0,0,1024,1024);
  const scale=1024/1200;ctx.globalCompositeOperation='lighten';
  for(const b of buildings){const [x,,z]=b.base;const [w,d]=b.size;const cx=(x+600)*scale,cy=(600-z)*scale;
   for(let i=8;i>=0;i--){const radius=i*.78;const v=Math.round((1-i/9)*255);ctx.fillStyle=`rgb(${v},${v},${v})`;ctx.fillRect(cx-(w*.46+radius)*scale,cy-(d*.46+radius)*scale,(w*.92+2*radius)*scale,(d*.92+2*radius)*scale);}
  }
  shoreTexture.needsUpdate=true;
 }
 const water=new T.Mesh(oceanGrid(),new T.ShaderMaterial({uniforms:{time:{value:0},wave:{value:.84},waveSpeed:{value:1.23},mirrorTex:{value:reflection.texture},mirrorVP:{value:project},hasMirror:{value:0},shore:{value:shoreTexture}},vertexShader:`uniform float time,wave,waveSpeed;varying vec3 wp;${waveField}
 void main(){wp=(modelMatrix*vec4(position,1.)).xyz;wp.xz+=floor(cameraPosition.xz/4.)*4.;
 float nearWave=1.-smoothstep(18.,38.,length(position.xy));
 wp.y+=swells(wp.xz*.66,time*waveSpeed).x*wave*nearWave;
 gl_Position=projectionMatrix*viewMatrix*vec4(wp,1.);}`,fragmentShader:`uniform float time,wave,waveSpeed;uniform sampler2D mirrorTex;uniform sampler2D shore;uniform mat4 mirrorVP;uniform float hasMirror;varying vec3 wp;${atmosphere}${waveField}
 float h2(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
 float noise2(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);return mix(mix(h2(i),h2(i+vec2(1,0)),u.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1)),u.x),u.y);}
 void main(){vec2 p=wp.xz;vec3 delta=cameraPosition-wp;float dist=length(delta);vec3 v=delta/max(dist,.001);
 float t=time*waveSpeed;float fade=1.-smoothstep(22.,105.,dist);
 vec3 waveData=swells(p*.66,t)+ripples(p*.66,t)*fade;
 vec2 a=-waveData.yz*wave*.66;
 vec3 n=normalize(vec3(a.x,1.,a.y));float fr=.024+.976*pow(1.-clamp(dot(n,v),0.,1.),5.);
 vec3 reflected=reflect(-v,n);vec3 reflectedSky=skyColor(vec3(reflected.x,max(.007,reflected.y),reflected.z));
 vec4 projected=mirrorVP*vec4(p.x,-.04,p.y,1.);vec2 uv=projected.xy/max(projected.w,.001)*.5+.5;
 uv+=a*(.012+.014*fade);float frame=smoothstep(0.,.055,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
 reflectedSky=mix(reflectedSky,texture2D(mirrorTex,clamp(uv,.001,.999)).rgb,frame*hasMirror*.94);
 fr=max(fr,.24+.25*pow(1.-abs(v.y),2.));
 float flow=noise2(p*.043+vec2(time*.008,-time*.011));
 float shoreMask=texture2D(shore,(p+600.)/1200.).r;
 vec3 body=mix(vec3(.007,.041,.056),vec3(.019,.17,.133),smoothstep(.10,.99,flow));
 body=mix(body,vec3(.075,.245,.193),shoreMask*.55);
 float ndh=max(dot(n,normalize(sunDir+v)),0.);float spec=pow(ndh,240.)*.85+pow(ndh,42.)*.052;vec3 c=mix(body,reflectedSky,fr)+spec*vec3(1.38,.79,.40);
 float rough=noise2(p*1.8+vec2(.2,-.3)*time)+.33*noise2(p*5.2-time*.21);
 float lace=1.-smoothstep(.07,.23,abs(sin(shoreMask*20.+rough*2.-time*.9)));
 float foam=smoothstep(.40,.78,shoreMask)*(1.-smoothstep(.92,1.,shoreMask))*smoothstep(.57,1.17,rough)*lace;
 float crest=smoothstep(.34,.48,waveData.x)*smoothstep(.71,1.13,rough);
 c=mix(c,vec3(.64,.77,.71),max(foam*.43,crest*.33));
 c=mix(c,skyColor(normalize(vec3(-v.x,.025,-v.z))),1.-exp(-dist*.00117));c=mix(c,skyColor(normalize(vec3(-v.x,0.,-v.z))),smoothstep(480.,1100.,dist));gl_FragColor=vec4(c,1.);${finish}}`}));water.frustumCulled=false;water.rotation.x=-Math.PI/2;water.position.y=-.04;world.add(water);
 function reflectScene(renderer,camera,time,lite){
  if(camera.position.y<.10)return;
  const width=lite?240:480,height=Math.max(100,Math.round(width/camera.aspect));if(reflection.width!==width||reflection.height!==height)reflection.setSize(width,height);
  camera.updateMatrixWorld();mirror.position.copy(camera.position);mirror.position.y=2*water.position.y-camera.position.y;
  camera.getWorldDirection(forward);forward.y*=-1;up.set(0,1,0).applyQuaternion(camera.quaternion);up.y*=-1;mirror.up.copy(up);mirror.lookAt(forward.add(mirror.position));mirror.updateMatrixWorld();mirror.projectionMatrix.copy(camera.projectionMatrix);
  project.multiplyMatrices(mirror.projectionMatrix,mirror.matrixWorldInverse);
  clip.setFromNormalAndCoplanarPoint(new T.Vector3(0,1,0),water.position).applyMatrix4(mirror.matrixWorldInverse,mat3.getNormalMatrix(mirror.matrixWorldInverse));
  cp.set(clip.normal.x,clip.normal.y,clip.normal.z,clip.constant);const e=mirror.projectionMatrix.elements;
  q.set((Math.sign(cp.x)+e[8])/e[0],(Math.sign(cp.y)+e[9])/e[5],-1,(1+e[10])/e[14]);cp.multiplyScalar(2/cp.dot(q));e[2]=cp.x;e[6]=cp.y;e[10]=cp.z+1-.002;e[14]=cp.w;
  const target=renderer.getRenderTarget(),oldTone=renderer.toneMapping;water.visible=false;sky.position.copy(mirror.position);
  try{renderer.toneMapping=T.NoToneMapping;renderer.setRenderTarget(reflection);renderer.render(world,mirror);water.material.uniforms.hasMirror.value=1;}
  finally{renderer.setRenderTarget(target);renderer.toneMapping=oldTone;water.visible=true;sky.position.copy(camera.position);}
 }
 return {sky,water,reflectScene,setShore};
}
