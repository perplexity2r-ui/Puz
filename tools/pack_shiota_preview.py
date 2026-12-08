import io,json,struct
from pathlib import Path
from PIL import Image
p=Path('uploads/Shiota.glb').read_bytes(); size=struct.unpack_from('<I',p,12)[0]; doc=json.loads(p[20:20+size]); data=p[28+size:]; images={o['bufferView']:o for o in doc['images'] if 'bufferView' in o}; out=bytearray()
for i,v in enumerate(doc['bufferViews']):
 off=v.get('byteOffset',0); block=data[off:off+v['byteLength']]
 if i in images:
  img=Image.open(io.BytesIO(block)); img.thumbnail((1024,1024),Image.Resampling.LANCZOS); dst=io.BytesIO();img.save(dst,'PNG',optimize=True);block=dst.getvalue();images[i]['mimeType']='image/png'
 v['byteOffset']=len(out);v['byteLength']=len(block);out+=block;out+=b'\0'*(-len(out)%4)
doc['buffers'][0]['byteLength']=len(out); hdr=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode();hdr+=b' '*(-len(hdr)%4)
asset=struct.pack('<4sIII4s',b'glTF',2,28+len(hdr)+len(out),len(hdr),b'JSON')+hdr+struct.pack('<I4s',len(out),b'BIN\0')+out
Path('assets/Shiota-preview.glb').write_bytes(asset);print(len(p),len(asset))
