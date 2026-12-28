"""Rebuild the bundled synthwave drive with Python 3, numpy and FFmpeg."""
from pathlib import Path
import math
import subprocess as sp
import tempfile
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W,H,FPS,SECONDS=960,540,24,24
rng=np.random.default_rng(42)
Y,X=np.mgrid[:H,:W].astype('f')
horizon=284
def rgb(v): return np.array(v,dtype='f')
def mix(a,b,x):
    return rgb(a)+(rgb(b)-rgb(a))*np.clip(x,0,1)[...,None]
sky=mix([12,6,40],[100,39,167],(Y/280)**1.4)
sky=mix(sky,[255,88,146],(Y-180)/110)
for x,y in rng.integers([2,2],[W-2,240],(430,2)):
    sky[y:y+1,x:x+2]+=rng.uniform(40,150)
R=np.hypot(X-480,Y-179)
sky+=np.exp(-R[...,None]/80)*rgb([180,58,18])
sun=(R<111)&((Y<155)|(np.mod(Y,13)>np.clip((Y-155)/16,1,9)))
sky[sun]=mix([255,244,137],[255,39,93],(Y-80)/166)[sun]
for i in range(3):
    u=np.arange(W)
    nodes=np.arange(-80,W+81,32+i*13)
    peaks=np.interp(u,nodes,rng.uniform(0.35,1,len(nodes)))
    peaks=285-peaks*(np.abs(u-480)*.35+36)*(1-i*.25)
    shade=np.maximum(0,np.gradient(peaks))
    color=rgb([70,26,126])*(1.1-.39*i)+np.clip(shade[:,None],0,1)*rgb([27,12,35])
    sky=np.where((Y>=peaks)[...,None],color[None,:,:],sky)
    sky[np.abs(Y-peaks)<1.1]=[161,74,222]
y,x=np.mgrid[1:H-horizon+1,:W].astype('f')
z=155/y
base=(x-W/2)/y
def image(t):
    frame=sky.copy()
    d=t*2.7
    side=base+np.sin(t*1.6)*np.minimum(.6,z*.16)
    a=np.abs(side)
    road=mix([22,10,46],[67,20,115],1-y/260)
    border=(a>1.41)
    road[border]*=.55
    line=(np.abs(np.mod((z+d)*1.25,1)-.5)<.013*z**1.4)
    lat=np.abs(np.mod(a-.41,1))<.021
    road[border&(line|lat)]=[134,45,210]
    road+=np.exp(-np.abs(a-1.42)[...,None]*10)*rgb([156,8,105])
    road[np.abs(a-1.42)<.024]=[255,140,237]
    road[(np.abs(a-.54)<.019)&(np.mod(z+d,1.8)<.94)]=[173,190,255]
    road+=np.exp(-y[...,None]/21)*rgb([183,54,102])
    frame[horizon:]=road
    for i in range(6,-1,-1):
        depth=(2.7*(3.25-t))%10.8+10.8*i
        if depth<.1: continue
        r=320/depth
        if r>780: continue
        cx=480-math.sin(t*1.6)*min(.6,depth*.16)*155/depth
        cy=horizon-95/depth
        thick=1+r*.035
        l=max(0,int(cx-r-8*thick)); h=min(W,int(cx+r+8*thick))
        b=min(H,int(horizon+155/depth))
        s=np.s_[:b,l:h]
        delta=np.abs(np.hypot(X[s]-cx,Y[s]-cy)-r)
        color=rgb([54,228,254] if int((t+.75)/4+i)%2 else [255,50,154])
        frame[s]+=np.exp(-delta[...,None]/(2*thick))*color*.54
        frame[s][delta<thick]=color
        frame[s][delta<thick*.27]=[255,245,255]
    frame+=max(0,1-abs(((t+.75+2)%4)-2)*5)*80
    return frame.clip(0,255).astype('uint8')
with tempfile.TemporaryDirectory() as td:
    sound=Path(td)/'whoosh.wav'
    rate=24000
    t=np.arange(SECONDS*rate)/rate
    noise=rng.normal(size=len(t))
    env=.018
    for i,peak in enumerate([3.25,7.25,11.25,15.25,19.25,23.25]):
        env=env+(.6 if i%2==0 else .19)*np.exp(-np.abs(t-peak)*4)
    samples=np.convolve(noise,np.ones(28)/6,'same')*env
    with wave.open(str(sound),'wb') as out:
        out.setparams((1,2,rate,0,'NONE','NONE'))
        out.writeframes((samples.clip(-1,1)*28500).astype('<i2').tobytes())
    proc=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r',str(FPS),'-i','-','-i',str(sound),'-c:v','libx264','-pix_fmt','yuv420p','-crf','21','-movflags','+faststart',str(ROOT/'web/drive.mp4')],stdin=sp.PIPE)
    for k in range(SECONDS*FPS): proc.stdin.write(image(k/FPS).tobytes())
    proc.stdin.close()
    assert proc.wait()==0
sp.run(['ffmpeg','-y','-loglevel','error','-ss','2.62','-i',str(ROOT/'web/drive.mp4'),'-frames:v','1','-q:v','2',str(ROOT/'web/cover.jpg')],check=True)
