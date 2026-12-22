#!/bin/sh
# OFL fonts from github.com/google/fonts. build.py draws the glyph outlines.
set -e
mkdir -p "$(dirname "$0")/fonts/src"
cd "$(dirname "$0")/fonts/src"
g=https://github.com/google/fonts/raw/main/ofl
curl -fsSL -o ZenOldMincho-SemiBold.ttf "$g/zenoldmincho/ZenOldMincho-SemiBold.ttf"
curl -fsSL -o ZenMaruGothic-Bold.ttf "$g/zenmarugothic/ZenMaruGothic-Bold.ttf"
