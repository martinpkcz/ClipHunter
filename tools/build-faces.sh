#!/bin/sh
set -eu
cd "$(dirname "$0")"
for p in opencv5 opencv4; do
    if pkg-config --exists "$p"; then
        model="$(pkg-config --variable=prefix "$p")/share/$p/haarcascades/haarcascade_frontalface_default.xml"
        [ -f "$model" ] || continue
        c++ -O2 -std=c++17 "-DCASCADE=\"$model\"" faces.cpp -o faces -Wl,--as-needed $(pkg-config --cflags --libs "$p")
        exit
    fi
done
echo "OpenCV development files or cascade model not found." >&2
exit 1
