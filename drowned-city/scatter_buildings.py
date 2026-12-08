"""Redistribute sector buildings across the flooded area without rebuilding them."""
import bpy, re, random, math
from collections import defaultdict

def scatter(scene):
 groups=defaultdict(list);fixed=defaultdict(list)
 for o in scene.objects:
  if o.type!='MESH':continue
  m=re.match(r'^(Сектор \d+\.\d+ / \d+) / ',o.name)
  if m:groups[m[1]].append(o)
  elif o.name.startswith(('Небоскрёб ', 'Накренившийся отель', 'Падающий корпус', 'Затонувшие офисы')) and 'обломки' not in o.name:fixed[o.name.split(' / ')[0]].append(o)
 def footprint(objects,base=False):
  pts=[(v.co.x+o.location.x,v.co.y+o.location.y) for o in objects for v in o.data.vertices if not base or v.co.z+o.location.z<8]
  return ((min(v[0] for v in pts)+max(v[0] for v in pts))/2,(min(v[1] for v in pts)+max(v[1] for v in pts))/2)
 rng=random.Random(18642);anchors=[footprint(o,True) for o in fixed.values()];assigned=[];found={}
 # Sample an irregular envelope, leaving open water at the outer edge and near the old interchange.
 for name in sorted(groups):
  best=None
  for _ in range(300):
   x=rng.uniform(-163,166);y=rng.uniform(74,418)
   if ((x-1)/182)**2+((y-226)/207)**2>1 or (x>35 and y<91):continue
   gap=min(math.dist((x,y),a) for a in anchors+assigned)
   if gap<15:continue
   score=min(gap,39)+rng.uniform(-12,8)
   if best is None or score>best[0]:best=score,x,y
  if best is None:raise RuntimeError('No clear site: '+name)
  _,x,y=best;assigned.append((x,y));found[name]=(x,y)
 for name,objs in groups.items():
  cx,cy=footprint(objs,True);x,y=found[name]
  for o in objs:o.location.x+=x-cx;o.location.y+=y-cy
 print('Redistributed',len(groups),'sector buildings')
