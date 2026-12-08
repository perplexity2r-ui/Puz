import * as T from '../three.js';
const shell=new T.SphereGeometry(1,32,20);
const material=new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{time:{value:0},dent:{value:0},opacity:{value:1}},vertexShader:`uniform float dent;varying vec3 n,v,p;void main(){p=position;vec3 shaped=position;float cap=smoothstep(.12,1.,position.y);shaped.y-=dent*cap;shaped.xz*=1.+dent*.32*(1.-abs(position.y));vec4 mv=modelViewMatrix*vec4(shaped,1.);n=normalize(normalMatrix*normal);v=-mv.xyz;gl_Position=projectionMatrix*mv;}`,fragmentShader:`uniform float time,opacity;varying vec3 n,v,p;
void main(){vec3 N=normalize(n),V=normalize(v);float f=pow(1.-max(dot(N,V),0.),2.7);vec3 H=normalize(V+vec3(-.44,.55,.7));float sp=pow(max(dot(N,H),0.),70.);
float film=.48+.23*sin(6.*p.y+2.*p.z+sin(p.x*5.-time*.55))+.10*sin(13.*p.x+10.*p.z+time*.8);float bands=14.*film*(.45+.55*abs(dot(N,V)))+5.*f;vec3 ir=.55+.45*cos(bands+vec3(1.9,0.,3.3));
float seam=pow(1.-clamp(abs(p.y+.56+.10*sin(p.x*4.)),0.,1.),45.);vec3 c=mix(vec3(.58,.78,.87),ir,.79)+vec3(.7,.92,1.)*sp*1.9+seam*vec3(.22,.62,.85);gl_FragColor=vec4(c,opacity*clamp(.035+f*.76+sp*.91+seam*.10,0.,.96));
#include <tonemapping_fragment>
#include <colorspace_fragment>
}`});
export function bounceBubbles(world){
 const list=[], old=new T.Vector3(), now=new T.Vector3(), delta=new T.Vector3(), point=new T.Vector3();let last=-Infinity;
 function add(x,y,z,r=1.32){const mesh=new T.Mesh(shell,material);mesh.scale.setScalar(r);mesh.position.set(x,y,z);mesh.renderOrder=5;world.add(mesh);
  const item={mesh,center:mesh.position,home:new T.Vector3(x,y,z),r,phase:list.length*1.61,spent:-Infinity,dent:0,alpha:1,kind:'bubble'};mesh.onBeforeRender=()=>{material.uniforms.dent.value=item.dent;material.uniforms.opacity.value=item.alpha;material.uniformsNeedUpdate=true;};list.push(item);return item;}
 function update(t,camera){material.uniforms.time.value=t;for(let i=list.length-1;i>=0;i--){const b=list[i];b.center.copy(b.home);b.center.y+=Math.sin(t*1.4+b.phase)*.23;const q=t-b.spent;
  const ring=(time,force)=>Math.sin(time*34)*Math.exp(-time*10)*force;
  let scale=1+(q>=0&&q<.46?ring(q,.16):0);b.dent=0;b.alpha=1;
  if(b.spring){const {start,duration,depth}=b.spring,u=(t-start)/duration;if(u<1)b.dent=depth*Math.sin(Math.PI*T.MathUtils.clamp(u,0,1));else if(u<3.5)b.dent=-ring((u-1)*duration,depth*.32);else b.spring=null;}
  if(b.mergeAt!==undefined)scale+=ring(Math.max(0,t-b.mergeAt),.21);
  if(b.popAt!==undefined){const u=(t-b.popAt)/.17;if(u>=1){world.remove(b.mesh);list.splice(i,1);continue;}b.alpha=(1-u)**2;scale*=1+.29*u;}
  b.mesh.scale.set(b.r*scale*(1+b.dent*.09),b.r*scale,b.r*scale*(1+b.dent*.09));b.mesh.visible=b.center.distanceToSquared(camera)<200**2;
 }}
 function contact(a,b,t){if(t-last<.33)return null;old.copy(a);old.y+=.76;now.copy(b);now.y+=.76;delta.subVectors(now,old);const len=delta.lengthSq();let nearest=null, best=Infinity;
  for(const o of list){if(o.popAt!==undefined||t<(o.armedAt??-Infinity)||t-o.spent<1.35)continue;const u=len?T.MathUtils.clamp(point.subVectors(o.center,old).dot(delta)/len,0,1):0;const d=point.copy(old).addScaledVector(delta,u).distanceToSquared(o.center);if(d<(o.r+.18)**2&&d<best){best=d;nearest=o;}}
  if(nearest){nearest.spent=t;last=t;}return nearest;
 }
 return {add,update,contact,list};
}
