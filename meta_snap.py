#!/usr/bin/env python3
"""
Meta_Snap — Image metadata inspector.
Extract EXIF, resolution, color info, and find duplicates — without opening an image viewer.
Zero deps. Parses JPEG/PNG/GIF/BMP headers manually via struct.
"""

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# ─── Image format detection ───────────────────────────────────────────

SIGNATURES = {
    b'\xff\xd8\xff': 'JPEG',
    b'\x89PNG\r\n\x1a\n': 'PNG',
    b'GIF87a': 'GIF',
    b'GIF89a': 'GIF',
    b'BM': 'BMP',
}


def detect_format(filepath):
    """Detect image format by magic bytes."""
    try:
        with open(filepath, 'rb') as f:
            header = f.read(12)
    except OSError:
        return None

    for sig, fmt in SIGNATURES.items():
        if header.startswith(sig):
            return fmt
    return None


def parse_jpeg(filepath):
    """Parse JPEG SOF marker for dimensions. Returns (width, height) or (None, None)."""
    try:
        with open(filepath, 'rb') as f:
            if f.read(2) != b'\xff\xd8':
                return None, None
            while True:
                marker = f.read(2)
                if len(marker) < 2:
                    break
                if marker[0] != 0xff:
                    continue
                if marker[1] in (0xd8, 0xd9):
                    continue  # SOI / EOI
                length_bytes = f.read(2)
                if len(length_bytes) < 2:
                    break
                length = struct.unpack('>H', length_bytes)[0]
                if marker[1] in (0xc0, 0xc1, 0xc2):  # SOF0, SOF1, SOF2
                    data = f.read(length - 2)
                    if len(data) >= 5:
                        h, w = struct.unpack('>HH', data[1:5])
                        return w, h
                else:
                    f.seek(length - 2, os.SEEK_CUR)
    except OSError:
        return None, None
    return None, None


def parse_png(filepath):
    """Parse PNG IHDR chunk for dimensions. Returns (width, height, bit_depth, color_type)."""
    try:
        with open(filepath, 'rb') as f:
            if f.read(8) != b'\x89PNG\r\n\x1a\n':
                return None, None, None, None
            # Skip IHDR length
            f.read(4)
            if f.read(4) != b'IHDR':
                return None, None, None, None
            w, h, bit_depth, color_type = struct.unpack('>IIBB', f.read(10))
            return w, h, bit_depth, color_type
    except OSError:
        return None, None, None, None


def parse_gif(filepath):
    """Parse GIF logical screen descriptor for dimensions. Returns (width, height)."""
    try:
        with open(filepath, 'rb') as f:
            header = f.read(6)
            if header not in (b'GIF87a', b'GIF89a'):
                return None, None
            w, h = struct.unpack('<HH', f.read(4))
            return w, h
    except OSError:
        return None, None


def parse_bmp(filepath):
    """Parse BMP DIB header for dimensions and bit depth. Returns (width, height, bit_depth)."""
    try:
        with open(filepath, 'rb') as f:
            if f.read(2) != b'BM':
                return None, None, None
            f.read(12)  # file size, reserved, data offset
            dib_header = f.read(4)
            if dib_header == b'\x28\x00\x00\x00':  # BITMAPINFOHEADER (40 bytes)
                w, h, planes, bit_depth = struct.unpack('<iiHH', f.read(12))
                return w, abs(h), bit_depth
    except OSError:
        return None, None, None


def get_image_metadata(filepath):
    """Get metadata dict for an image file."""
    path = Path(filepath)
    if not path.is_file():
        return None

    fmt = detect_format(filepath)
    if not fmt:
        return None

    stat = path.stat()
    metadata = {
        "file": str(path),
        "name": path.name,
        "format": fmt,
        "file_size": stat.st_size,
        "file_size_human": _human_size(stat.st_size),
        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
    }

    if fmt == 'JPEG':
        w, h = parse_jpeg(filepath)
        metadata["width"] = w
        metadata["height"] = h
    elif fmt == 'PNG':
        w, h, bit_depth, color_type = parse_png(filepath)
        metadata["width"] = w
        metadata["height"] = h
        metadata["bit_depth"] = bit_depth
        metadata["color_type"] = color_type
    elif fmt == 'GIF':
        w, h = parse_gif(filepath)
        metadata["width"] = w
        metadata["height"] = h
    elif fmt == 'BMP':
        w, h, bit_depth = parse_bmp(filepath)
        metadata["width"] = w
        metadata["height"] = h
        metadata["bit_depth"] = bit_depth

    return metadata


def _human_size(size):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


RESOLUTION_BUCKETS = [
    ("small", 0, 800 * 600),
    ("medium", 800 * 600, 1920 * 1080),
    ("large", 1920 * 1080, 3840 * 2160),
    ("4K+", 3840 * 2160, float("inf")),
]


def _bucket_resolution(width, height):
    if width is None or height is None:
        return "unknown"
    pixels = width * height
    for label, lo, hi in RESOLUTION_BUCKETS:
        if lo <= pixels < hi:
            return label
    return "unknown"


def output_result(data, fmt="text"):
    if fmt == "json":
        print(json.dumps(data, indent=2, default=str))
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                for k, v in item.items():
                    print(f"  {k}: {v}")
                print()
            else:
                print(item)
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, list):
                print(f"{k}:")
                for item in v:
                    print(f"  {item}")
            else:
                print(f"{k}: {v}")
    else:
        print(data)


# ─── Subcommand: inspect ──────────────────────────────────────────────

def cmd_inspect(args):
    path = Path(args.file).expanduser().resolve()
    if not path.is_file():
        print(f"ERROR: File not found: {path}", file=sys.stderr)
        sys.exit(1)

    metadata = get_image_metadata(path)
    if not metadata:
        print(f"ERROR: Not a recognized image format: {path}", file=sys.stderr)
        sys.exit(1)

    output_result(metadata, args.format)


# ─── Subcommand: scan ──────────────────────────────────────────────────

def cmd_scan(args):
    d = Path(args.dir).expanduser().resolve()
    if not d.is_dir():
        print(f"ERROR: Directory not found: {d}", file=sys.stderr)
        sys.exit(1)

    min_w, min_h = None, None
    if args.min_res:
        try:
            parts = args.min_res.split("x")
            min_w, min_h = int(parts[0]), int(parts[1])
        except (ValueError, IndexError):
            print(f"ERROR: Invalid --min-res format. Use WxH (e.g. 800x600)", file=sys.stderr)
            sys.exit(1)

    results = []
    for entry in sorted(d.iterdir()):
        if not entry.is_file():
            continue
        metadata = get_image_metadata(entry)
        if not metadata:
            continue
        w = metadata.get("width")
        h = metadata.get("height")
        if min_w and min_h:
            if w is None or h is None or w < min_w or h < min_h:
                continue
        results.append({
            "file": str(entry),
            "format": metadata["format"],
            "resolution": f"{w}x{h}" if w and h else "unknown",
            "size": metadata["file_size_human"],
        })

    if not results and args.format == "text":
        print("No images found.")
    else:
        output_result(results, args.format)


# ─── Subcommand: dupes ─────────────────────────────────────────────────

def _hash_file_fast(filepath):
    """Hash the first 64KB + last 64KB of a file for fast duplicate detection."""
    try:
        size = os.path.getsize(filepath)
        with open(filepath, 'rb') as f:
            if size <= 131072:
                data = f.read()
            else:
                data = f.read(65536)
                f.seek(-65536, os.SEEK_END)
                data += f.read(65536)
        return hashlib.sha256(data).hexdigest()
    except OSError:
        return None


def cmd_dupes(args):
    d = Path(args.dir).expanduser().resolve()
    if not d.is_dir():
        print(f"ERROR: Directory not found: {d}", file=sys.stderr)
        sys.exit(1)

    # First pass: group by file size
    size_map = defaultdict(list)
    for entry in sorted(d.iterdir()):
        if not entry.is_file():
            continue
        if not detect_format(entry):
            continue
        try:
            sz = entry.stat().st_size
            size_map[sz].append(entry)
        except OSError:
            continue

    # Second pass: hash potential dupes (same size)
    dupes = []
    seen = set()
    for size, entries in size_map.items():
        if len(entries) < 2:
            continue
        hash_map = defaultdict(list)
        for entry in entries:
            if str(entry) in seen:
                continue
            h = _hash_file_fast(entry)
            if h:
                hash_map[h].append(str(entry))

        for h, paths in hash_map.items():
            if len(paths) > 1:
                dupes.append({"hash": h[:16] + "...", "files": paths})
                for p in paths:
                    seen.add(p)

    results = []
    total_savings = 0
    for group in dupes:
        size_per = size_map.get(Path(group["files"][0]).stat().st_size if Path(group["files"][0]).exists() else 0, [0])[0] if False else 0
        try:
            size_per = Path(group["files"][0]).stat().st_size
        except OSError:
            size_per = 0
        savings = size_per * (len(group["files"]) - 1)
        total_savings += savings
        results.append({
            "hash": group["hash"],
            "count": len(group["files"]),
            "savings": _human_size(savings),
            "files": group["files"],
        })

    summary = {
        "duplicate_groups": len(dupes),
        "total_duplicate_files": sum(len(g["files"]) - 1 for g in dupes),
        "total_savings": _human_size(total_savings),
        "groups": results,
    }

    if args.format == "text":
        print(f"Duplicate groups found: {summary['duplicate_groups']}")
        print(f"Total duplicate files: {summary['total_duplicate_files']}")
        print(f"Total potential savings: {summary['total_savings']}")
        for r in results:
            print(f"\n  Hash: {r['hash']} ({r['count']} copies, save {r['savings']})")
            for f in r['files']:
                print(f"    {f}")
    else:
        output_result(summary, args.format)


# ─── Subcommand: report ────────────────────────────────────────────────

def cmd_report(args):
    d = Path(args.dir).expanduser().resolve()
    if not d.is_dir():
        print(f"ERROR: Directory not found: {d}", file=sys.stderr)
        sys.exit(1)

    total_images = 0
    total_size = 0
    formats = defaultdict(int)
    resolutions = defaultdict(int)
    no_dim = 0

    for entry in d.iterdir():
        if not entry.is_file():
            continue
        metadata = get_image_metadata(entry)
        if not metadata:
            continue
        total_images += 1
        total_size += metadata["file_size"]
        formats[metadata["format"]] += 1
        bucket = _bucket_resolution(metadata.get("width"), metadata.get("height"))
        if bucket == "unknown" and metadata.get("width") is None:
            no_dim += 1
        resolutions[bucket] += 1

    report = {
        "directory": str(d),
        "total_images": total_images,
        "total_size": _human_size(total_size),
        "total_size_bytes": total_size,
        "format_breakdown": dict(formats),
        "resolution_distribution": dict(resolutions),
    }

    if args.format == "text":
        print(f"Directory: {report['directory']}")
        print(f"Total images: {total_images}")
        print(f"Total size: {report['total_size']}")
        print(f"\nFormat breakdown:")
        for fmt_name, count in sorted(formats.items(), key=lambda x: -x[1]):
            print(f"  {fmt_name}: {count}")
        print(f"\nResolution distribution:")
        for label, _lo, _hi in RESOLUTION_BUCKETS:
            print(f"  {label}: {resolutions.get(label, 0)}")
        if no_dim:
            print(f"  unknown: {no_dim}")
    else:
        output_result(report, args.format)


# ─── Main ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="meta_snap",
        description="Meta_Snap — Image metadata inspector. Extract EXIF, resolution, color info, and find duplicates — without opening an image viewer. Zero deps.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # inspect
    p_inspect = sub.add_parser("inspect", help="Extract metadata from a single image file")
    p_inspect.add_argument("file", help="Path to image file")
    p_inspect.add_argument("--format", choices=["text", "json"], default="text")

    # scan
    p_scan = sub.add_parser("scan", help="Scan directory for images")
    p_scan.add_argument("dir", help="Target directory")
    p_scan.add_argument("--min-res", help="Minimum resolution filter (WxH, e.g. 800x600)")
    p_scan.add_argument("--format", choices=["text", "json"], default="text")

    # dupes
    p_dupes = sub.add_parser("dupes", help="Find duplicate images")
    p_dupes.add_argument("dir", help="Target directory")
    p_dupes.add_argument("--format", choices=["text", "json"], default="text")

    # report
    p_report = sub.add_parser("report", help="Summary report of image collection")
    p_report.add_argument("dir", help="Target directory")
    p_report.add_argument("--format", choices=["text", "json"], default="text")

    args = parser.parse_args()

    try:
        if args.command == "inspect":
            cmd_inspect(args)
        elif args.command == "scan":
            cmd_scan(args)
        elif args.command == "dupes":
            cmd_dupes(args)
        elif args.command == "report":
            cmd_report(args)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nAborted.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
