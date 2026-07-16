---
name: pdf-size-compressor-skill
description: >-
  Compress a PDF to a specified maximum file size while retaining computer-screen readability.
  Use when asked to shrink, reduce, optimize, or compress a PDF (especially below 10 MB),
  verify page count and final size, or visually check sample pages after compression.
license: MIT
activation: /pdf-size-compressor-skill
metadata:
  author: Codex
  version: 1.0.0
  created: 2026-07-16
  last_reviewed: 2026-07-16
  review_interval_days: 90
provenance:
  maintainer: unknown
  version: 1.0.0
  created: 2026-07-16
---
# /pdf-size-compressor-skill

Compress PDFs to a strict size limit without silently dropping pages. It preserves the page layout and color, then uses a staged rendering strategy to find the clearest result that meets the limit.

## When to Use

Use this skill for requests such as “compress this PDF below 10 MB,” “reduce a portfolio PDF for upload,” or “make this PDF smaller but still readable on a computer.”

Do not use it for a request that requires selectable text, editing, annotations, signatures, hyperlinks, or print-quality output to remain intact: this workflow rasterizes pages to meet aggressive limits.

## Prerequisites

- Python 3.10 or newer.
- Packages in `requirements.txt`: PyMuPDF, Pillow, ReportLab.
- Disk space for temporary rendered pages, typically 2-4 times the target PDF size.

## Workflow

1. Inspect the source PDF's page count and size.
2. Inspect and report the source file's page count and size, then ask the user to choose a mode before starting compression. Do not start compression until the user selects one:
   - `fast` — quickly produces the first version below the requested cap.
   - `quality` — prioritizes the clearest configured screen result below the cap; it may take longer.
3. Run `scripts/compress_pdf.py` with the source, output path, requested size limit, and selected mode.
4. Confirm the output is at or below the limit and has exactly the original page count.
5. Render and visually inspect the cover, a middle page, and the final page. If a fine-detail page is not legible, explain the size-versus-detail tradeoff and offer a larger limit rather than claiming it is clear.
6. Keep the original file untouched. Delete only temporary files created by this skill after verification.

## Commands

```powershell
python scripts/compress_pdf.py `
  --input "C:\path\source.pdf" `
  --output "C:\path\source-under-10mb.pdf" `
  --max-mb 10 `
  --mode fast
```

`--mode fast` is the existing, quick upload mode. It tries progressively smaller settings and stops at the first successful output.

`--mode quality` starts at 300 DPI and works downward until it finds the sharpest configured result that stays below the requested limit. It is intended for portfolios, design boards, small text, and fine linework, and can take longer. To avoid memory failures on very large pages, it skips profiles whose rendered pages exceed a safe pixel limit.

When this skill is used interactively, present the two modes after locating and inspecting the supplied PDF, and wait for the user's choice. The `fast` command-line default exists only for direct command-line use.

Use `--min-dpi 60` for a hard upload limit when normal screen reading is sufficient. Use `--min-dpi 100` when readability is more important than whether a very low limit can be achieved.

## Verification

Never report success based only on the file size. Verify all of the following:

- Output size is no larger than `--max-mb` MiB.
- Output page count equals the original page count.
- The PDF opens without errors.
- Sample renders include page 1, a middle page, and the last page.

## Error Handling

The script writes machine-readable JSON errors to standard error and exits with code 1. If no tested setting reaches the target, it leaves no partial output and reports the smallest size it produced.

## Anti-goals

Do not activate for general PDF questions. Wait for an explicit `/pdf-size-compressor-skill` invocation or a clear PDF-compression request.
