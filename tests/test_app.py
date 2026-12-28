"""Integration tests use a real decoder and encoder, but do not require a TCP port."""
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import json
import re
import shutil
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from cliphunter import Handler, WEB, Workspace, clip_options
from engine import (rank,parse_srt,srt,caption_file,Task,probe,render,analyze,
                    Cancelled,capabilities,face_path)


CLIP=dict(start=1,end=2.5,mode="crop",quality=720,style="gold",ratio="vertical",x=.5,y=.5)
OPTS=dict(count=3,length=7,srt="",lang="",whisper=False,model="tiny")


class Logic(unittest.TestCase):
    def test_srt(self):
        cues=[(0.25,2.1,"Přichází žluťoučký kůň"),(10,12.77,"Wow {test}")]
        self.assertEqual(parse_srt(srt(cues).replace("\n","\r\n")),cues)
        self.assertIn("Wow (test)",caption_file(cues,720,1280,"gold"))
        with self.assertRaises(ValueError): parse_srt("bad time")

    def test_rank(self):
        quiet=[0]*400
        reaction=rank(quiet,quiet,100,10,3,[(55,56,"No way!")])
        self.assertLessEqual(reaction[0]["start"],55)
        self.assertGreaterEqual(reaction[0]["end"],56)
        self.assertEqual(len(reaction),3)
        peak=quiet.copy()
        peak[270]=5
        for clips in (reaction,rank(peak,quiet,100,10,6)):
            items=sorted(clips,key=lambda c:c["start"])
            self.assertTrue(all(a["end"]<=b["start"] for a,b in zip(items,items[1:])))
        self.assertEqual(rank(peak,quiet,100,10,1)[0]["peak"],67.5)

    def test_bounds(self):
        for changes in (dict(start=3),dict(x=float("nan")),dict(mode="other"),dict(end=200)):
            with self.assertRaises(ValueError): clip_options(dict(CLIP,**changes),24)

    def test_markup(self):
        html=(WEB/"index.html").read_text(encoding="utf-8")
        ids=re.findall(' id="([^"]+)"',html)
        self.assertEqual(len(ids),len(set(ids)))
        script=(WEB/"app.js").read_text(encoding="utf-8")
        references=set(re.findall(r"(?:\$|click)\('([^']+)'",script))
        self.assertFalse(references-set(ids))


class FakeSocket:
    def __init__(self,data):
        self.data=BytesIO(data)
        self.written=BytesIO()
    def makefile(self,*args,**kwargs): return self.data
    def sendall(self,data): self.written.write(data)


class Flow(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.ws=Workspace(self.root)
        self.task=Task(self.root)

    def req(self,path,body=None,extra="",expect=200):
        method="GET" if body is None else "POST"
        if body is None: body=b""
        if isinstance(body,dict): body=json.dumps(body).encode()
        head=(f"{method} {self.ws.token}{path} HTTP/1.0\r\nHost: localhost\r\n"
              f"Content-Length: {len(body)}\r\nX-ClipHunter: 1\r\n{extra}\r\n")
        socket=FakeSocket(head.encode()+body)
        Handler(socket,("127.0.0.1",0),SimpleNamespace(ws=self.ws,host="localhost"))
        headers,data=socket.written.getvalue().split(b"\r\n\r\n",1)
        self.assertIn(f" {expect} ".encode(),headers.splitlines()[0])
        return data

    def wait(self):
        self.ws.thread.join(90)
        state=json.loads(self.req("status"))
        self.assertEqual(state["state"],"done",state)
        return state["result"]

    def test_http_pipeline(self):
        self.assertIn(b"ClipHunter",self.req(""))
        self.req("demo",{},extra="Origin: https://unrelated.invalid\r\n",expect=403)
        self.req("upload",(WEB/"drive.mp4").read_bytes())
        self.assertAlmostEqual(self.wait()["duration"],24,places=1)
        self.req("analyze",OPTS)
        self.assertEqual(len(self.wait()["clips"]),3)
        self.req("render",dict(clips=[CLIP,dict(CLIP,ratio="square",mode="fit"),
            dict(CLIP,ratio="wide")],srt=srt([(0,2,"Příliš")])) )
        result=self.wait()
        base="download/"+result["folder"]+"/"
        with zipfile.ZipFile(BytesIO(self.req(base+"ClipHunter.zip"))) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()),6)
        for i,size in enumerate([(720,1280),(720,720),(1280,720)],1):
            name=f"ClipHunter-{i:02}.mp4"
            meta=json.loads(sp.check_output(["ffprobe","-v","error","-of","json","-show_streams",
                                              str(self.root/result["folder"]/name)]))["streams"]
            self.assertEqual((meta[0]["width"],meta[0]["height"]),size)
            self.assertAlmostEqual(float(meta[0]["duration"]),1.5,delta=.09)
            self.assertEqual(meta[1]["codec_name"],"aac")
            self.assertEqual(self.req(base+name,extra="Range: bytes=4-7\r\n",expect=206),b"ftyp")
        self.assertEqual(parse_srt(self.req(base+"ClipHunter-01.srt").decode()),[(0,1,"Příliš")])
        self.req("clear",{})
        self.assertEqual(list(self.root.iterdir()),[])

    def test_silent(self):
        self.task.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=160x240:d=2",
                       "-an","-c:v","libx264","-f","mp4","input.media"])
        m=probe(self.task)
        self.assertFalse(m["audio"])
        result=analyze(self.task,m,OPTS)
        self.assertEqual(result["clips"][0]["end"],2)
        render(self.task,m,dict(CLIP,start=0,end=1,mode="fit"),[],1,1,self.root)

    def test_motion_crop(self):
        shutil.copyfile(WEB/"drive.mp4",self.root/"input.media")
        meta=probe(self.task)
        with patch("engine.face_path",return_value=([(0,.1,.5),(.5,.9,.5)],True)):
            render(self.task,meta,dict(CLIP,mode="face"),[],1,1,self.root)
        self.assertTrue((self.root/"ClipHunter-01.mp4").stat().st_size>10000)

    @unittest.skipUnless(capabilities()["face"],"optional OpenCV")
    def test_face_fallback(self):
        shutil.copyfile(WEB/"drive.mp4",self.root/"input.media")
        self.assertEqual(face_path(self.task,probe(self.task),0,1),([],False))

    def test_cancel(self):
        self.task.stop.set()
        with self.assertRaises(Cancelled): self.task.tick("",0)


if __name__=="__main__":
    unittest.main()
