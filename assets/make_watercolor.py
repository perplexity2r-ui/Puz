"""Create a tileable pigment-and-paper texture for the city materials."""
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
from pathlib import Path
N=512;rng=np.random.default_rng(3122)
def field(n):
 a=rng.random((n,n));f=np.fft.fftshift(np.fft.fft2(a));b=np.zeros((N,N),complex);k=N//2-n//2;b[k:k+n,k:k+n]=f;a=np.fft.ifft2(np.fft.ifftshift(b)).real;return (a-a.mean())/a.std()
a,b,c,d=(field(n) for n in (6,14,36,116));pigment=np.tanh(.67*a+.38*b+.19*c)*.24+.035*d;edge=np.exp(-np.abs(.72*a+.39*b+.14*c-.37)*15)*(.06+.04*np.clip(d,-1,1));paper=rng.normal(0,.045,(N,N))+.037*field(190);wash=.64+pigment-edge+paper
strokes=Image.new('L',(N,N),128);draw=ImageDraw.Draw(strokes)
for j in range(240):
 x,y=rng.integers(0,N,2);l=rng.integers(8,78);w=rng.integers(1,5);color=int(rng.integers(90,163));
 for u in (-N,0,N):
  for v in (-N,0,N):draw.line([(x+u,y+v),(x+u+1,y+v+l*.54),(x+u-1,y+v+l)],fill=color,width=int(w))
s=np.asarray(strokes.filter(ImageFilter.GaussianBlur(.8)))/255-.5
tex=np.dstack((wash+s*.55,.53+.17*np.tanh(b*.8+a*.26)+.045*c,.56+paper*1.5+s*.70));Image.fromarray(np.uint8(np.clip(tex,0,1)*255)).save(Path(__file__).with_name('watercolor-grain.png'))
