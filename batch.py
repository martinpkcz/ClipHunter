"""Noninteractive clip export. Does not launch a server or a browser."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from cliphunter import Workspace, WEB
from engine import Task


class ConsoleTask(Task):
    def tick(self, message, value):
        old = self.status.get("message")
        super().tick(message, value)
        if old != message:
            print(message, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, nargs="?", help="local file (default: demo)")
    parser.add_argument("-o", "--output", type=Path, default=Path("clips"),
                        help="new directory, never overwritten")
    parser.add_argument("--length", type=float, help="1–180 seconds")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--ratio", choices=["vertical","square","wide"], default="vertical")
    parser.add_argument("--quality", type=int, choices=[720,1080], default=1080)
    parser.add_argument("--mode", choices=["crop","fit","face"], default="crop")
    parser.add_argument("--style", choices=["white","gold","off"], default="white")
    parser.add_argument("--lang", default="")
    captions = parser.add_mutually_exclusive_group()
    captions.add_argument("--srt",type=Path)
    captions.add_argument("--whisper",choices=["tiny","base","small"])
    args=parser.parse_args()
    if args.output.exists(): parser.error("Choose an unused output directory.")
    source = args.video or WEB/"drive.mp4"
    if not source.is_file(): parser.error("Video not found.")
    with tempfile.TemporaryDirectory(prefix="cliphunter-") as root:
        ws = Workspace(Path(root).resolve())
        task = ConsoleTask(ws.path)
        shutil.copyfile(source,ws.path/"input.media")
        ws.process(task,"upload",{})
        text = args.srt.read_text(encoding="utf-8-sig") if args.srt else ""
        opts = dict(length=args.length if args.length is not None else (30 if args.video else 7),
                    count=args.count,lang=args.lang,model=args.whisper or "base",
                    whisper=bool(args.whisper),srt=text)
        analysis = ws.process(task,"analyze",opts)
        clips = [dict(c,ratio=args.ratio,quality=args.quality,x=.5,y=.5,
                      mode=args.mode,style=args.style) for c in analysis["clips"]]
        result = ws.process(task,"render",dict(clips=clips,srt=analysis["srt"]))
        shutil.copytree(ws.path/result["folder"],args.output)
        report = dict(clips=clips,results=result["files"])
        (args.output/"clips.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
        print(args.output.resolve())


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError) as exc:
        raise SystemExit(str(exc))
