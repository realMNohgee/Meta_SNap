# Meta_Snap
![CI](https://github.com/realMNohgee/Meta_Snap/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg) ![License](https://img.shields.io/badge/license-MIT-blue.svg)

**Image metadata inspector.** Extract EXIF, resolution, color info, and find duplicates — without opening an image viewer. Zero dependencies.

Parses JPEG, PNG, GIF, and BMP headers manually using Python's `struct` — no PIL, no Pillow, no external libraries.

## Installation

```bash
# Clone the repo
git clone git@github.com:realMNohgee/Meta_Snap.git
cd Meta_Snap

# Run directly
python3 meta_snap.py --help
```

## Usage

```bash
# Inspect a single image
python3 meta_snap.py inspect photo.jpg

# Inspect with JSON output
python3 meta_snap.py inspect photo.png --format json

# Scan a directory for all images
python3 meta_snap.py scan ./pictures

# Scan with minimum resolution filter
python3 meta_snap.py scan ./pictures --min-res 1920x1080

# Find duplicate images
python3 meta_snap.py dupes ./pictures

# Generate a summary report
python3 meta_snap.py report ./pictures
```

## Subcommands

| Command | Description | Key Options |
|---------|------------|-------------|
| `inspect` | Extract metadata from a single image | `--format` |
| `scan` | Scan directory for all images | `--min-res WxH` |
| `dupes` | Find duplicate images by hash | — |
| `report` | Summary report with format/resolution breakdown | — |

All subcommands support `--format text|json`.

## Supported Formats

| Format | Detection | Dimensions | Extra Info |
|--------|-----------|------------|------------|
| JPEG | Magic bytes `FF D8 FF` | SOF marker parsing | — |
| PNG | Magic bytes `89 50 4E 47` | IHDR chunk | Bit depth, color type |
| GIF | Magic bytes `GIF87a` / `GIF89a` | Logical screen descriptor | — |
| BMP | Magic bytes `BM` | DIB header | Bit depth |

## Multi-Domain Use Cases

| Domain | Use Case |
|--------|----------|
| **Photography** | Audit photo libraries for metadata and resolution |
| **Web Development** | Find unoptimized images, check dimensions |
| **Data Management** | Identify duplicate images wasting disk space |
| **Digital Forensics** | Extract image metadata without specialized tools |
| **Content Creation** | Report on asset libraries by format and resolution |
| **DevOps** | Script image inventory checks in CI/CD pipelines |

## Features

- 🚀 Zero dependencies — Python 3.7+ stdlib only
- 🔍 Manual header parsing (JPEG SOF, PNG IHDR, GIF LSD, BMP DIB)
- 📏 Resolution and dimension extraction
- 🔎 Duplicate detection via content hashing
- 📊 Summary reports with format and resolution distribution
- 📤 JSON output for scripting

## License

MIT — see [LICENSE](LICENSE).

---

Built for the [Hermtica Marketplace](https://hermtica.com).
