#!/bin/sh
# OFL fonts from github.com/google/fonts; build.py subsets them into each SVG.
set -e
cd "$(dirname "$0")/fonts" && mkdir -p src && cd src
g=https://github.com/google/fonts/raw/main/ofl
curl -fsSL -o ZenOldMincho-SemiBold.ttf "$g/zenoldmincho/ZenOldMincho-SemiBold.ttf"
for w in Regular Medium Bold; do
  curl -fsSL -o "ZenMaruGothic-$w.ttf" "$g/zenmarugothic/ZenMaruGothic-$w.ttf"
done
