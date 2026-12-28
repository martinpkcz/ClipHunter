# Contributing to ClipHunter

Please describe the source container, operating system, Python and FFmpeg versions, expected behavior and a minimal reproducible example. Use the bundled demo or media you can share publicly. Remove private paths, local session URLs, recordings and transcripts from issue reports.

Run these checks at the project root before submitting a change.

```bash
python3 -m unittest discover -s tests -v
node --check web/app.js
node tests/ui.cjs
```

For UI changes, open the editor, try the demo, adjust the second clip, export one checked clip, then verify the downloaded MP4 and SRT. For detection changes, include a synthetic case in the suite and note when false positives may increase. Keep the basic workflow usable without a network connection or machine learning packages.

Useful contributions include language-specific reaction phrases with tests, keyboard navigation improvements and reproducible codec compatibility reports. Avoid committing user media, installed dependencies or compiled binaries.
