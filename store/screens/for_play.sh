#!/bin/sh
# Numbered JPEGs in the order of the store page: for_play.sh PICTURES_DIR OUTPUT_DIR
mkdir -p "$2"; n=0
for name in flood-map hand-flood-modeler print-layout topography processing bathymetry earthquakes symbology; do
  n=$((n + 1)); ffmpeg -v error -y -i "$1/$name.png" -pix_fmt yuvj444p -q:v 3 "$2/$n-$name.jpg"
done
ls -la "$2"
