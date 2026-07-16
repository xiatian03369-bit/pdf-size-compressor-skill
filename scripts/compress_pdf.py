#!/usr/bin/env python3
"""Compress a PDF below a strict size limit while preserving all pages.

The script renders each PDF page to JPEG at staged resolutions and qualities, then
rebuilds a layout-preserving PDF. This is appropriate for screen-readable upload
copies where a file-size cap is more important than retaining a selectable text layer.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

MISSING_PACKAGES: list[str] = []

try:
    import fitz
except ImportError:
    fitz = None
    MISSING_PACKAGES.append("PyMuPDF")

try:
    from PIL import Image
except ImportError:
    Image = None
    MISSING_PACKAGES.append("Pillow")

try:
    from reportlab.pdfgen import canvas
except ImportError:
    canvas = None
    MISSING_PACKAGES.append("ReportLab")


FAST_PROFILES = ((150, 82), (120, 70), (100, 55), (72, 40), (60, 35), (60, 30))
# Ordered from best screen detail to most aggressive compression. Quality mode
# begins at 300 DPI, so its first compliant result is the sharpest tested option.
QUALITY_PROFILES = (
    (300, 95), (300, 90), (260, 92), (240, 90), (220, 88), (200, 86),
    (180, 84), (160, 82), (150, 82), (120, 70), (100, 55), (72, 40),
    (60, 35), (60, 30),
)
MAX_RENDER_PIXELS = 100_000_000


def fail(message: str, error_type: str, hint: str) -> None:
    print(json.dumps({"error": message, "error_type": error_type, "hint": hint}, ensure_ascii=False), file=sys.stderr)
    raise SystemExit(1)


def validate_paths(input_path: Path, output_path: Path, max_mb: float, min_dpi: int) -> None:
    """Validate user-facing inputs before processing."""
    if not input_path.is_file() or input_path.suffix.lower() != ".pdf":
        fail("--input must be an existing PDF file", "validation", "Provide an absolute or relative .pdf path.")
    if output_path.suffix.lower() != ".pdf":
        fail("--output must end in .pdf", "validation", "Use an output filename such as compressed.pdf.")
    if max_mb <= 0:
        fail("--max-mb must be greater than zero", "validation", "Use a positive number, for example 10.")
    if not 36 <= min_dpi <= 300:
        fail("--min-dpi must be between 36 and 300", "validation", "Use 60 for upload copies or 100 for higher readability.")
    if input_path.resolve() == output_path.resolve():
        fail("Input and output paths must be different", "validation", "Choose a new output filename to preserve the original PDF.")


def render_pages(source: Path, page_dir: Path, dpi: int, quality: int) -> tuple[int, list[tuple[float, float]]]:
    """Render all pages to JPEG and return page count and original page sizes."""
    document = fitz.open(source)
    sizes: list[tuple[float, float]] = []
    try:
        for page in document:
            sizes.append((page.rect.width, page.rect.height))
            pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), colorspace=fitz.csRGB, alpha=False)
            image_path = page_dir / f"page-{page.number + 1:04}.jpg"
            with Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples) as image:
                image.save(image_path, "JPEG", quality=quality, optimize=True, progressive=True)
    finally:
        document.close()
    return len(sizes), sizes


def assemble_pdf(page_dir: Path, output_path: Path, sizes: list[tuple[float, float]]) -> None:
    """Build a PDF with original page dimensions from the rendered JPEG pages."""
    pdf = canvas.Canvas(str(output_path), pageCompression=1)
    for image_path, (width, height) in zip(sorted(page_dir.glob("page-*.jpg")), sizes, strict=True):
        pdf.setPageSize((width, height))
        pdf.drawImage(str(image_path), 0, 0, width=width, height=height)
        pdf.showPage()
    pdf.save()


def verify_output(output_path: Path, expected_pages: int, limit_bytes: int) -> tuple[bool, int]:
    """Confirm the rebuilt PDF opens, retains all pages, and meets the size limit."""
    size = output_path.stat().st_size
    document = fitz.open(output_path)
    try:
        page_count_matches = document.page_count == expected_pages
    finally:
        document.close()
    return page_count_matches and size <= limit_bytes, size


def profile_pixel_count(source: Path, dpi: int) -> int:
    """Estimate rendered RGB pixels so oversized pages do not exhaust memory."""
    document = fitz.open(source)
    try:
        scale = dpi / 72
        return int(sum(page.rect.width * scale * page.rect.height * scale for page in document))
    finally:
        document.close()


def compress(input_path: Path, output_path: Path, max_mb: float, min_dpi: int, mode: str) -> dict[str, object]:
    """Create a fast upload copy or the sharpest tested copy within the limit."""
    limit_bytes = int(max_mb * 1024 * 1024)
    source_profiles = FAST_PROFILES if mode == "fast" else QUALITY_PROFILES
    profiles = [profile for profile in source_profiles if profile[0] >= min_dpi]
    if not profiles:
        profiles = [(min_dpi, 30)]
    work_dir = Path(tempfile.mkdtemp(prefix="pdf-size-compressor-"))
    smallest_size: int | None = None
    skipped_profiles: list[tuple[int, int]] = []
    try:
        for dpi, quality in profiles:
            if profile_pixel_count(input_path, dpi) > MAX_RENDER_PIXELS:
                skipped_profiles.append((dpi, quality))
                continue
            page_dir = work_dir / f"{dpi}-{quality}"
            page_dir.mkdir()
            candidate = work_dir / f"candidate-{dpi}-{quality}.pdf"
            expected_pages, sizes = render_pages(input_path, page_dir, dpi, quality)
            assemble_pdf(page_dir, candidate, sizes)
            valid, size = verify_output(candidate, expected_pages, limit_bytes)
            smallest_size = size if smallest_size is None else min(smallest_size, size)
            if valid:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(candidate, output_path)
                return {"success": True, "output": str(output_path), "bytes": size, "pages": expected_pages, "dpi": dpi, "quality": quality, "mode": mode, "skipped_profiles": skipped_profiles}
            shutil.rmtree(page_dir)
        return {"success": False, "smallest_bytes": smallest_size, "limit_bytes": limit_bytes}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    """Parse arguments, run compression, and emit structured results."""
    parser = argparse.ArgumentParser(description="Compress a PDF below a size limit.")
    parser.add_argument("--input", type=Path, help="Existing source PDF")
    parser.add_argument("--output", type=Path, help="New compressed PDF")
    parser.add_argument("--max-mb", type=float, help="Maximum output size in MiB")
    parser.add_argument("--min-dpi", type=int, default=60, help="Minimum allowed render resolution (36-300, default: 60)")
    parser.add_argument("--mode", choices=("fast", "quality"), default="fast", help="fast stops at the first compliant result; quality selects the sharpest tested result within the limit")
    parser.add_argument("--check-prereqs", action="store_true", help="Check runtime dependencies and exit")
    parser.add_argument("--diagnostics", action="store_true", help="Print script capabilities and exit")
    args = parser.parse_args()
    if args.check_prereqs:
        ready = not MISSING_PACKAGES
        print(json.dumps({"ready": ready, "checks": [{"check": "python-packages", "required": "PyMuPDF, Pillow, ReportLab", "missing": MISSING_PACKAGES, "ok": ready}]}))
        if not ready:
            raise SystemExit(1)
        return
    if args.diagnostics:
        print(json.dumps({"skill": "pdf-size-compressor-skill", "version": "1.0.1", "harness_level": "basic", "commands": ["compress", "--check-prereqs", "--diagnostics"], "harness_features": {"input_validation": True, "output_sanity": True}, "ready": not MISSING_PACKAGES}))
        return
    if MISSING_PACKAGES:
        fail("Required Python packages are missing", "dependency", f"Install them with: pip install -r requirements.txt (missing: {', '.join(MISSING_PACKAGES)})")
    if args.input is None or args.output is None or args.max_mb is None:
        fail("--input, --output, and --max-mb are required for compression", "validation", "Run with --help to see a complete example.")
    validate_paths(args.input, args.output, args.max_mb, args.min_dpi)
    result = compress(args.input, args.output, args.max_mb, args.min_dpi, args.mode)
    if not result["success"]:
        fail("No tested compression profile reached the requested size limit", "runtime", f"Smallest result was {result['smallest_bytes']} bytes; increase --max-mb or lower --min-dpi.")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
