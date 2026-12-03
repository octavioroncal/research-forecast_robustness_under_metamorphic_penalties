#!/bin/sh
set -eu
cd "$(dirname "$0")/journal"
mkdir -p build
exec tectonic --outdir build "$@" manuscript.tex
