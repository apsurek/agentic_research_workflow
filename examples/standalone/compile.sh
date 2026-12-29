#!/bin/sh
set -eu
out=${1:-${TEX_OUTPUT_DIR:?supply an output directory}}
mkdir -p "$out"
exec latexmk -norc -pdf -recorder -interaction=nonstopmode -halt-on-error "-outdir=$out" paper.tex
