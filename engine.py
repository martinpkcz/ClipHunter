"""Signal analysis, caption timing and local rendering. Core requires only FFmpeg."""
from __future__ import annotations
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, pstdev
import importlib.util
import json
import math
import os
import re
import subprocess as sp
import sys
import threading

ROOT = Path(__file__).resolve().parent
FPS = 4
FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,flv,mpeg,mpegts,ogg,asf"
INPUT = ["-protocol_whitelist", "file", "-format_whitelist", FORMATS]
FF = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
SIZES = {"vertical": (1080,1920), "square": (1080,1080), "wide": (1920,1080)}
NATIVE = ROOT / "tools" / ("faces.exe" if os.name=="nt" else "faces")


def capabilities():
    return dict(face=bool(NATIVE.is_file() or importlib.util.find_spec("cv2")),
                whisper=bool(importlib.util.find_spec("faster_whisper")))


class Cancelled(Exception):
    pass


class Task:
    def __init__(self, path):
        self.path = Path(path)
        self.stop = threading.Event()
        self.status = {"state":"busy","progress":0,"message":"Příprava…"}

    def tick(self, message, value):
        if self.stop.is_set():
            raise Cancelled()
        self.status = dict(state="busy",progress=round(value),message=message)

    def run(self, args, monitor=None):
        with (self.path/"error.log").open("wb") as err, sp.Popen(
                args, cwd=self.path, stderr=err, stdout=sp.PIPE, stdin=sp.DEVNULL) as p:
            try:
                while True:
                    if self.stop.is_set():
                        raise Cancelled()
                    if monitor:
                        monitor()
                    try:
                        data = p.communicate(timeout=.25)[0]
                        break
                    except sp.TimeoutExpired:
                        pass
            finally:
                if p.poll() is None:
                    p.kill()
                    p.communicate()
        if p.returncode:
            msg = (self.path/"error.log").read_text(errors="replace").strip()
            raise ValueError(msg[-600:] or "FFmpeg nedokázal zpracovat soubor.")
        return data


def probe(task):
    meta = json.loads(task.run(["ffprobe","-v","error",*INPUT,"-show_streams",
        "-show_format","-of","json","input.media"]))
    streams = meta.get("streams",[])
    vid = next((s for s in streams if s["codec_type"]=="video" and not
                s.get("disposition",{}).get("attached_pic")),None)
    if not vid:
        raise ValueError("Chybí obrazová stopa. Vyber video.")
    duration = float(vid.get("duration") or meta["format"].get("duration",0))
    if not math.isfinite(duration) or duration<1 or duration>43200:
        raise ValueError("Délka videa musí být mezi 1 sekundou a 12 hodinami.")
    w,h = vid["width"],vid["height"]
    rotation = next((s["rotation"] for s in vid.get("side_data_list",[]) if "rotation" in s),0)
    if int(rotation)%180: w,h=h,w
    return dict(duration=duration,width=w,height=h,stream=vid["index"],
                audio=any(s["codec_type"]=="audio" for s in streams))


def signals(task, meta):
    duration=meta["duration"]
    n=math.ceil(duration*FPS)
    def read(video):
        # Bound decoded memory by reading one 250 ms sample at a time.
        fmt = (["-map",f"0:{meta['stream']}","-vf",f"fps={FPS},scale=64:36:flags=area,format=gray",
                "-f","rawvideo"] if video else
               ["-map","0:a:0","-ac","1","-ar","8000","-f","s16le"])
        size=64*36 if video else 16000//FPS
        values=[]
        prev=None
        with sp.Popen([*FF,*INPUT,"-i","input.media",*fmt,"pipe:1"],cwd=task.path,
                      stdout=sp.PIPE,stderr=sp.DEVNULL) as pipe:
            try:
                while len(values)<n:
                    block=pipe.stdout.read(size)
                    if not block: break
                    if task.stop.is_set(): raise Cancelled()
                    if video:
                        value=sum(abs(x-y) for x,y in zip(prev,block))/size if prev else 0
                        prev=block
                        if len(values)%8==0:
                            task.tick("Hledám střihy a zvukové špičky",5+72*len(values)/n)
                    else:
                        samples=array("h",block)
                        if sys.byteorder!="little": samples.byteswap()
                        rms=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))
                        value=math.log1p(rms/50)
                    values.append(value)
            finally:
                if pipe.poll() is None:
                    pipe.kill()
                pipe.stdout.close()
        if not values: raise ValueError("Nepodařilo se načíst obraz nebo zvuk.")
        return values+[0.0]*(n-len(values))
    with ThreadPoolExecutor(2) as pool:
        a=pool.submit(read,False) if meta["audio"] else None
        motion=read(True)
        audio=a.result() if a else [0]*n
    return audio,motion


STAMP=r"(\d{1,3}):(\d\d):(\d\d)[,.](\d{1,3})"
TIMES=re.compile(STAMP+r"\s*-->\s*"+STAMP)
def parse_srt(text):
    def seconds(h,m,s,ms):
        return 3600*int(h)+60*int(m)+int(s)+int(ms.ljust(3,"0"))/1000
    cues=[]
    for block in re.split(r"\n[ \t]*\n",text.replace("\r","").strip()):
        match=TIMES.search(block)
        if not match: continue
        a,b=seconds(*match.groups()[:4]),seconds(*match.groups()[4:])
        words=" ".join(re.sub(r"<[^>]*>","",block[match.end():]).split())
        if b>a and words: cues.append((a,b,words))
    if text.strip() and not cues:
        raise ValueError("Neplatné SRT. Zkontroluj časové značky a prázdné řádky.")
    return sorted(cues)


def stamp(t):
    m,ms=divmod(round(t*1000),1000)
    m,s=divmod(m,60)
    h,m=divmod(m,60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def srt(cues):
    return "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{line}" for i,(a,b,line)
                       in enumerate(cues,1))


REACTION = re.compile(r"\b(what|omg|wow|bro|no way|oh my|insane|wait|aha|ty jo|kámo|počkej|neee+|hahaha+|smích|laughs?|screams?)\b|[!?]{2}",re.I)
def rank(audio,motion,duration,length,count,cues=()):
    size=len(audio)
    def standard(values):
        avg=mean(values)
        dev=max(.01,pstdev(values))
        return [min(5,max(0,(v-avg)/dev)) for v in values]
    sound=standard(audio)
    action=standard(motion)
    rises=standard([max(0,v-mean(audio[max(0,i-8):i] or [v])) for i,v in enumerate(audio)])
    bonus=[0]*size
    for a,b,line in cues:
        if REACTION.search(line):
            for i in range(int(a*FPS),min(size,int(b*FPS)+1)): bonus[i]=2.4
    raw=[.56*s+.33*r+.47*m+t for s,r,m,t in zip(sound,rises,action,bonus)]
    strength=[.6*r+.4*mean(raw[max(0,i-4):i+5]) for i,r in enumerate(raw)]
    length=min(duration,length)
    total=min(count,max(1,int(duration/length)))
    selected=[]
    for i in sorted(range(size),key=lambda j:-strength[j]):
        t=i/FPS
        start=max(0,min(duration-length,t-.55*length))
        if any(abs(start-c["start"])<length-.001 for c in selected): continue
        if bonus[i]: reason="Reakce v titulcích"
        elif strength[i]<.12: reason="Rovnoměrná pasáž"
        elif .47*action[i]>.56*sound[i]+.33*rises[i]: reason="Změna obrazu"
        elif rises[i]>sound[i]: reason="Skok hlasitosti"
        else: reason="Výrazný zvuk"
        selected.append(dict(start=round(start,3),end=round(start+length,3),
                             peak=round(t,3),reason=reason))
        if len(selected)>=total: break
    return selected


def transcribe(task, lang, model):
    if not capabilities()["whisper"]: raise ValueError("Nejdřív nainstaluj faster-whisper.")
    task.tick("Připravuji zvuk pro Whisper",78)
    task.run([*FF,*INPUT,"-i","input.media","-map","0:a:0","-ac","1","-ar","16000","speech.wav"])
    task.tick("Whisper načítá model. Při prvním použití ho stáhne.",79)
    from faster_whisper import WhisperModel
    engine=WhisperModel(model,device="cpu",compute_type="int8")
    segments,info=engine.transcribe(str(task.path/"speech.wav"),language=lang or None,
                                    vad_filter=True,beam_size=2,word_timestamps=True)
    cues=[]
    for seg in segments:
        task.tick("Whisper přepisuje řeč",80+18*seg.end/max(1,info.duration))
        words=seg.words or []
        if not words: cues.append((seg.start,seg.end,seg.text.strip()))
        for i in range(0,len(words),5):
            part=words[i:i+5]
            cues.append((part[0].start,part[-1].end,"".join(w.word for w in part).strip()))
    return srt(cues)


def analyze(task,meta,opts):
    cached=task.path/"signals.json"
    if cached.exists():
        audio,motion=json.loads(cached.read_text())
    else:
        audio,motion=signals(task,meta)
        cached.write_text(json.dumps((audio,motion)))
    text=opts["srt"]
    if opts["whisper"]:
        if not meta["audio"]: raise ValueError("Video je bez zvuku.")
        try:
            text=transcribe(task,opts["lang"],opts["model"])
        finally:
            (task.path/"speech.wav").unlink(missing_ok=True)
    task.tick("Vybírám nejlepší úseky",99)
    clips=rank(audio,motion,meta["duration"],opts["length"],opts["count"],parse_srt(text))
    signal=audio if max(audio)>.01 else motion
    top=max(.001,max(signal))
    step=max(1,len(signal)//480)
    wave=[round(max(signal[i:i+step])/top,3) for i in range(0,len(signal),step)]
    return dict(clips=clips,wave=wave,srt=text)


def caption_file(cues,w,h,style):
    size=round(min(w*.079,h*.079))
    color="&H0000F2FF" if style=="gold" else "&H00FFFFFF"
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Clip,Arial,{size},{color},&H000000FF,&H00090910,&H80000000,-1,0,0,0,100,100,0,0,1,{max(2,size//15)},2,2,{w//14},{w//14},{int(h*.18)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def mark(t): return stamp(t).replace(",",".")[:-1]
    effect=r"{\fscx84\fscy84\t(0,105,\fscx104\fscy104)\t(105,175,\fscx100\fscy100)\fad(35,65)}"
    lines=[]
    for a,b,line in cues:
        clean=line.translate(str.maketrans({"\\":"／","{":"(","}":")"}))
        lines.append(f"Dialogue: 0,{mark(a)},{mark(b)},Clip,,0,0,0,,{effect}{clean}")
    return header+"\n".join(lines)+"\n"


def face_path(task,meta,start,duration):
    """Sample faces at 2 fps, hold through dropouts and interpolate 10 updates/s."""
    task.tick("Hledám obličej",2)
    if not capabilities()["face"]: raise ValueError("Chybí OpenCV.")
    width=480
    height=max(2,round(width*meta["height"]/meta["width"]))
    if height>2500: raise ValueError("Nepodporovaný poměr stran pro sledování.")
    task.run([*FF,"-ss",str(start),*INPUT,"-i","input.media","-t",str(duration),
              "-map",f"0:{meta['stream']}","-vf",f"fps=2,scale={width}:{height},format=gray",
              "-f","rawvideo","faces.gray"])
    points=[]
    if NATIVE.is_file():
        data=task.run([str(NATIVE),str(width),str(height)])
        points=json.loads(data)
    else:
        import cv2
        import numpy as np
        detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        with (task.path/"faces.gray").open("rb") as f:
            while frame:=f.read(width*height):
                task.tick("Sleduji pohyb obličeje",3+16*len(points)/(2*duration))
                img=np.frombuffer(frame,dtype=np.uint8).reshape((height,width))
                found=detector.detectMultiScale(cv2.equalizeHist(img),1.12,5,minSize=(22,22))
                if len(found):
                    x,y,w,h=map(int,max(found,key=lambda r:r[2]*r[3]))
                    points.append([(x+w/2)/width,(y+h*.55)/height])
                else: points.append(None)
    (task.path/"faces.gray").unlink(missing_ok=True)
    pos=next((p for p in points if p),None)
    if not pos: return [],False
    updates=[]
    for i,point in enumerate(points):
        target=point or pos
        after=[a+.55*(b-a) if abs(b-a)>.022 else a for a,b in zip(pos,target)]
        for j in range(5):
            updates.append(((5*i+j)/10,*(a+(b-a)*j/5 for a,b in zip(pos,after))))
        pos=after
    return updates,True


def filters(w,h,mode,x,y,points,burn):
    if mode=="fit":
        graph=(f"split=2[base][front];[base]scale={w}:{h}:force_original_aspect_ratio=increase,"
               f"crop={w}:{h},setsar=1,boxblur=24:2,eq=brightness=-0.16[bg];"
               f"[front]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
               "setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1")
    else:
        graph=f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,"
        if points:
            graph+="sendcmd=f=track.txt,"
            x,y=points[0][1:]
        graph+=f"crop@cam={w}:{h}:iw*{x:.6f}-ow/2:ih*{y:.6f}-oh/2,setsar=1"
    if burn: graph+=",ass=clip.ass"
    return graph+",format=yuv420p"


def render(task,meta,opts,cues,index,total,out):
    start,end=opts["start"],opts["end"]
    duration=end-start
    w,h=SIZES[opts["ratio"]]
    if opts["quality"]==720: w,h=w*2//3,h*2//3
    name=f"ClipHunter-{index:02}"
    part=[(max(0,a-start),min(duration,b-start),line) for a,b,line in cues if a<end and b>start]
    burn=part and opts["style"]!="off"
    if part:
        (out/(name+".srt")).write_text(srt(part),encoding="utf-8")
    if burn:
        (task.path/"clip.ass").write_text(caption_file(part,w,h,opts["style"]),encoding="utf-8")
    points=[]
    if opts["mode"]=="face":
        points,found=face_path(task,meta,start,duration)
        if found:
            commands=[f"{t:.2f} crop@cam x iw*{x:.6f}-ow/2, crop@cam y ih*{y:.6f}-oh/2;"
                      for t,x,y in points]
            (task.path/"track.txt").write_text("\n".join(commands)+"\n")
    graph=filters(w,h,opts["mode"],opts["x"],opts["y"],points,burn)
    log=task.path/"progress.log"
    log.unlink(missing_ok=True)
    def progress():
        t=0
        if log.exists():
            values=re.findall(r"out_time_us=(\d+)",log.read_text(errors="ignore"))
            if values: t=min(1,int(values[-1])/1e6/duration)
        task.tick(f"Exportuji klip {index} z {total}",100*(index-1+t)/total)
    progress()
    task.run([*FF,"-progress","progress.log","-ss",str(start),*INPUT,"-i","input.media",
              "-t",str(duration),"-map",f"0:{meta['stream']}","-map","0:a:0?",
              "-map_metadata","-1","-map_chapters","-1","-vf",graph,"-c:v","libx264",
              "-preset","veryfast","-crf","19","-threads","6","-c:a","aac","-b:a","160k",
              "-movflags","+faststart",str(out/(name+".mp4"))])
    return dict(name=name,subs=bool(part),fallback=opts["mode"]=="face" and not points)
