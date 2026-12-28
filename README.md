# ClipHunter

**Find and cut short clips from local video on your own computer.** A Czech-language editor with a Python command line, FFmpeg rendering and optional offline speech recognition.

[Český návod a instalace](START-CZ.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

![Neon Drive, the original synthetic demo included in ClipHunter](web/cover.jpg)

## Start locally

Use Python 3.10+ and a recent FFmpeg distribution with ffprobe, libx264, AAC and libass. Add ffmpeg and ffprobe to PATH. For optional extensions, Python 3.12 x64 is recommended. The core has no third-party Python dependencies.

| Platform | Start editor | Install optional features first |
| --- | --- | --- |
| Linux | `bash start.sh` | `bash install-ai.sh` |
| Windows | `start.bat` | `install-ai.bat` with the Python 3.12 launcher |

Run the start command from the project folder. Keep the terminal open. If the browser does not open, visit the full loopback URL printed there. Try **Vyzkoušet ukázkové video** for a 24-second test drive with three suggested clips and example captions. The sample captions are authored titles. The demo has sound effects and no speech.

The server binds to 127.0.0.1 on an ephemeral port. Use one tab per process. Download your exports before changing the source or quitting with Ctrl+C. Reloading the page discards the editor state. For manual launch, use `python3 cliphunter.py --no-browser`. Set `--temp-dir` to an existing directory on a drive with enough free space.

## Workflow

- Import a local MP4, MOV, MKV, WebM or AVI. Browser support varies. Request a compatible proxy if playback fails.
- Pick a target duration and up to 12 suggestions. Adjust timing, add or delete ranges, use the timeline and select clips independently of preview.
- Choose vertical 9:16, square 1:1 or landscape 16:9. Use a fixed crop, blurred background or optional face tracking. Change settings per clip or apply them to all.
- Import and edit UTF-8 SRT or transcribe with faster-whisper. Render animated white or yellow captions, or keep sidecar SRT only. Captions are clipped and shifted to each export.
- Export H.264 MP4 with AAC when an audio track is present. Choose 720 or 1080 on the shorter edge. Preview the actual renders and download individually or as a ZIP.

## Batch mode

No browser or listening port required. Pass a new output directory. With no source path, the bundled demo is used.

```bash
python3 batch.py --srt tools/example.srt --style gold -o demo-clips
python3 batch.py recording.mp4 --count 5 --length 25 --mode fit --quality 720 -o highlights
.venv/bin/python batch.py interview.mp4 --whisper base --lang en --mode face -o interview-clips
python3 batch.py --help
```

On Windows use `py -3` or `.venv\Scripts\python.exe`. The output contains individual renders, matching subtitles where present, a media archive and a JSON report with source times in seconds.

## How selection works

The engine samples grayscale frames at 4 Hz, calculates mean absolute pixel differences, and measures log RMS volume and recent volume rises in 250 ms audio windows. It standardizes each signal within the source and adds a small Czech/English reaction vocabulary bonus when captions are present. It smooths nearby peaks, places each peak near 55% of the clip and greedily keeps non-overlapping windows. Strong neighboring peaks and short inputs can produce fewer clips than requested.

These are editorial suggestions. Game audio, cuts and background noise can dominate the rankings. There is no trained humor, scream or virality classifier. Review the boundaries for speech and context. Silent videos use image changes. Automatic selection supports sources from 1 second to 12 hours and targets from 1 to 180 seconds. Manual clips can be as short as 0.25 seconds.

Optional faster-whisper runs multilingual models on the CPU in int8 mode. Model files download on first use and are cached locally. Transcription can be slow on long files. Cancellation waits for the current model operation. OpenCV detects the biggest frontal face twice per second. Interpolated crop commands smooth the motion during export. There is no identity recognition. The live preview approximates subtitle styling and does not simulate face movement.

## Privacy and storage

The browser sends the source to the local process only. The application has no analytics or publishing integration. Internet access is needed for dependency installation and uncached speech models. FFmpeg reads a temporary copy and uses the first audio stream. Keep space for the source, PCM audio if transcribing, proxy if requested, exports and ZIP. Normal exit cleans temporary working files. An abrupt shutdown may leave a cliphunter- folder in the temporary directory. Keep the session URL private, use trusted media and keep FFmpeg updated.

## Development

- `engine.py` handles analysis, caption timing, tracking and rendering.
- `cliphunter.py` serves the UI and manages a single workspace. `batch.py` uses the same processing code.
- `web/` contains the Czech interface, SVG mark, original demo and cover frame.
- `tools/demo.py` regenerates the demo with NumPy and FFmpeg. `tools/build-faces.sh` builds an optional Linux helper for systems with OpenCV development files and Haar cascades.
- `python3 -m unittest discover -s tests -v` runs signal, validation, HTTP handler and FFmpeg integration tests. `node tests/ui.cjs` exercises editor state with a lightweight simulated DOM.

MIT applies to this project's code and bundled original demo. External tools, packages and model weights retain their respective licenses. FFmpeg, OpenCV, Whisper models and third-party binaries are not bundled.
