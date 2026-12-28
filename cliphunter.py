"""One private ClipHunter workspace per process. No external web dependencies."""
from __future__ import annotations
import argparse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import re
import secrets
import shutil
import tempfile
import threading
import webbrowser
import zipfile

from engine import (ROOT,INPUT,FF,SIZES,Task,Cancelled,capabilities,probe,
                    analyze,parse_srt,render)

WEB=ROOT/"web"
STATIC={"":"index.html","style.css":"style.css","app.js":"app.js","cover.jpg":"cover.jpg",
        "drive.mp4":"drive.mp4","icon.svg":"icon.svg"}


def number(x,low,high):
    v=float(x)
    if not math.isfinite(v) or not low<=v<=high: raise ValueError("Číslo je mimo rozsah.")
    return v


def choice(x,options):
    if x not in options: raise ValueError("Neplatná volba.")
    return x


def settings(data):
    return dict(length=number(data["length"],1,180),count=int(number(data["count"],1,12)),
                whisper=bool(data["whisper"]),model=choice(data["model"],["tiny","base","small"]),
                lang=choice(data["lang"],["","cs","en","sk","de","ru","es","pl"]),
                srt=str(data["srt"]))


def clip_options(data,duration):
    start=number(data["start"],0,duration)
    end=min(duration,number(data["end"],0,duration+.01))
    if not .25<=end-start<=180.01:
        raise ValueError("Klip musí trvat od 0,25 do 180 sekund.")
    return dict(start=start,end=end,ratio=choice(data["ratio"],SIZES),
                quality=choice(data["quality"],[720,1080]),style=choice(data["style"],["off","white","gold"]),
                mode=choice(data["mode"],["crop","face","fit"]),
                x=number(data["x"],0,1),y=number(data["y"],0,1))


class Workspace:
    def __init__(self,path):
        self.path=path
        self.lock=threading.Lock()
        self.token="/"+secrets.token_urlsafe(24)+"/"
        self.task=None
        self.meta=None
        self.thread=None

    def start(self,action,data):
        task=Task(self.path)
        self.task=task
        def execute():
            try:
                result=self.process(task,action,data)
                if task.stop.is_set(): raise Cancelled()
                task.status=dict(state="done",result=result)
            except Cancelled:
                task.status=dict(state="cancelled")
            except Exception as exc:
                task.status=dict(state="error",message=str(exc)[:800])
        self.thread=threading.Thread(target=execute,daemon=True)
        self.thread.start()

    def process(self,task,action,data):
        if action in ("upload","demo"):
            self.meta=probe(task)
            return self.meta
        if not self.meta: raise ValueError("Nejdřív vyber video.")
        if action=="analyze":
            return analyze(task,self.meta,settings(data))
        if action=="proxy":
            task.tick("Připravuji náhled pro prohlížeč",15)
            task.run([*FF,*INPUT,"-i","input.media","-map",f"0:{self.meta['stream']}","-map","0:a:0?",
                      "-vf","scale=-2:480","-c:v","libx264","-preset","ultrafast","-crf","25",
                      "-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart","preview.mp4"])
            return {}
        if action!="render": raise ValueError("Neznámá akce.")
        if not 1<=len(data["clips"])<=12: raise ValueError("Vyber 1 až 12 klipů.")
        clips=[clip_options(c,self.meta["duration"]) for c in data["clips"]]
        cues=parse_srt(data["srt"])
        folder=secrets.token_hex(6)
        out=self.path/folder
        out.mkdir()
        results=[]
        try:
            for i,clip in enumerate(clips,1):
                results.append(render(task,self.meta,clip,cues,i,len(clips),out))
            task.tick("Balení souborů",99)
            files=sorted(out.iterdir())
            with zipfile.ZipFile(out/"ClipHunter.zip","w") as archive:
                for f in files:
                    archive.write(f,f.name)
        except Exception:
            shutil.rmtree(out,ignore_errors=True)
            raise
        return dict(folder=folder,files=results)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def route(self):
        ws=self.server.ws
        route=self.path.split("?")[0]
        if self.headers.get("Host")!=self.server.host or not route.startswith(ws.token):
            self.send_error(404)
            return None
        return route[len(ws.token):]

    def headers_common(self):
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")

    def reply(self,obj,code=200):
        b=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.headers_common()
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def serve(self,file,download=False):
        if not file.is_file(): return self.send_error(404)
        size=file.stat().st_size
        lo,hi=0,size-1
        byte_range=re.fullmatch(r"bytes=(\d+)-(\d*)",self.headers.get("Range",""))
        if byte_range:
            lo=int(byte_range[1])
            hi=min(hi,int(byte_range[2] or hi))
            if lo>hi: return self.send_error(416)
        self.send_response(206 if byte_range else 200)
        self.headers_common()
        if byte_range: self.send_header("Content-Range",f"bytes {lo}-{hi}/{size}")
        self.send_header("Accept-Ranges","bytes")
        mime={".js":"text/javascript",".css":"text/css",".svg":"image/svg+xml",
              ".mp4":"video/mp4",".html":"text/html; charset=utf-8"}
        self.send_header("Content-Type",mime.get(file.suffix) or mimetypes.guess_type(str(file))[0] or "application/octet-stream")
        self.send_header("Content-Length",str(hi-lo+1))
        if download: self.send_header("Content-Disposition",f'attachment; filename="{file.name}"')
        self.end_headers()
        try:
            with file.open("rb") as f:
                f.seek(lo)
                while lo<=hi:
                    chunk=f.read(min(hi-lo+1,512*1024))
                    if not chunk: break
                    self.wfile.write(chunk)
                    lo+=len(chunk)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def do_GET(self):
        key=self.route()
        if key is None: return
        ws=self.server.ws
        if key in STATIC: return self.serve(WEB/STATIC[key])
        if key=="caps": return self.reply(capabilities())
        if key=="status": return self.reply(ws.task.status if ws.task else {"state":"idle"})
        if key=="preview.mp4": return self.serve(ws.path/key)
        if re.fullmatch(r"(download|watch)/[a-f0-9]{12}/ClipHunter(-\d\d\.(mp4|srt)|\.zip)",key):
            kind,folder,name=key.split("/")
            return self.serve(ws.path/folder/name,kind=="download")
        self.send_error(404)

    def do_POST(self):
        key=self.route()
        if key is None: return
        if (self.headers.get("X-ClipHunter")!="1" or
            self.headers.get("Origin","http://"+self.server.host)!="http://"+self.server.host):
            return self.send_error(403)
        ws=self.server.ws
        if key=="cancel":
            if ws.task: ws.task.stop.set()
            return self.reply({})
        try:
            with ws.lock:
                if ws.task and ws.task.status["state"]=="busy":
                    return self.reply({"error":"Probíhá jiná úloha."},409)
                length=int(self.headers.get("Content-Length","0"))
                if key in ("demo","upload","clear"):
                    if key=="upload":
                        if not 1<=length<=shutil.disk_usage(ws.path).free-1024**2*64:
                            raise ValueError("Soubor je prázdný nebo chybí místo pro místní kopii.")
                        with (ws.path/"incoming").open("wb") as f:
                            while length:
                                part=self.rfile.read(min(1024**2,length))
                                if not part: raise ValueError("Přenos byl přerušen.")
                                f.write(part)
                                length-=len(part)
                    ws.meta=None
                    for entry in ws.path.iterdir():
                        if entry.name=="incoming" and key=="upload": continue
                        if entry.is_dir(): shutil.rmtree(entry)
                        else: entry.unlink()
                    if key=="clear": return self.reply({})
                    if key=="demo": shutil.copyfile(WEB/"drive.mp4",ws.path/"input.media")
                    else: (ws.path/"incoming").replace(ws.path/"input.media")
                    data={}
                elif key in ("analyze","render","proxy"):
                    if not 0<=length<=12*1024**2: raise ValueError("Příliš velká data.")
                    data=json.loads(self.rfile.read(length))
                else: return self.send_error(404)
                ws.start(key,data)
            self.reply({"ok":True})
        except (OSError,ValueError) as e:
            self.reply({"error":str(e)},400)


def main():
    parser=argparse.ArgumentParser(description="ClipHunter local video editor")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--temp-dir",type=Path)
    args=parser.parse_args()
    for binary in ("ffmpeg","ffprobe"):
        if not shutil.which(binary): raise SystemExit("Install FFmpeg and ffprobe first. See README.md.")
    with tempfile.TemporaryDirectory(prefix="cliphunter-",dir=args.temp_dir) as d:
        ws=Workspace(Path(d).resolve())
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            server.ws=ws
            server.host=f"127.0.0.1:{server.server_port}"
            url="http://"+server.host+ws.token
            print(f"ClipHunter 1.0  |  Ctrl+C = stop\n{url}",flush=True)
            if not args.no_browser: webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                if ws.task: ws.task.stop.set()
                if ws.thread: ws.thread.join()

if __name__=="__main__":
    main()
