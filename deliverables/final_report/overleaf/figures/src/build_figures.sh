#!/bin/sh
# Rebuild all figure PDFs from the TikZ sources (requires pdflatex).
# Usage: sh build_figures.sh   (run inside figures/src)
for f in fig_*.tex; do
  b="${f%.tex}"
  pdflatex -interaction=nonstopmode -halt-on-error "$f" >/dev/null 2>&1 || echo "FAILED: $f"
  cp "$b.pdf" "../$b.pdf"
done
rm -f *.aux *.log
