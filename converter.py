"""
YouTube-to-MP3 Converter
-------------------------
A command-line tool that retrieves the highest-quality available audio
stream from YouTube using yt-dlp and converts it to MP3 at a configurable
bitrate using FFmpeg.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("Error: the 'yt-dlp' package is not installed.")
    print("Install it with: pip install -r requirements.txt")
    sys.exit(1)

VALID_BITRATES = ["128", "192", "256", "320"]


def check_ffmpeg_installed() -> bool:
    """Return True if FFmpeg is available on the system PATH."""
    return shutil.which("ffmpeg") is not None


def sanitize_filename(name: str) -> str:
    """Remove characters that are invalid in common operating systems."""
    cleaned = re.sub(r'[\\/:*?"<>|]', "", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned if cleaned else "untitled"


def is_valid_youtube_url(url: str) -> bool:
    """Perform a basic check that the string resembles a YouTube URL."""
    pattern = r"^(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+"
    return re.match(pattern, url.strip()) is not None


def build_output_path(output_dir: Path, title: str, overwrite: bool) -> Path:
    """Build a safe MP3 path without overwriting files unintentionally."""
    safe_title = sanitize_filename(title)
    candidate = output_dir / f"{safe_title}.mp3"

    if overwrite or not candidate.exists():
        return candidate

    counter = 1
    while True:
        candidate = output_dir / f"{safe_title} ({counter}).mp3"
        if not candidate.exists():
            return candidate
        counter += 1


def download_and_convert(url: str, bitrate: str, output_dir: Path, overwrite: bool) -> bool:
    """Download one video's best audio and convert it to MP3."""
    if not is_valid_youtube_url(url):
        print(f"  [SKIPPED] Invalid YouTube URL: {url}")
        return False

    output_dir.mkdir(parents=True, exist_ok=True)
    probe_opts = {"quiet": True, "no_warnings": True, "skip_download": True}

    try:
        with yt_dlp.YoutubeDL(probe_opts) as probe:
            info = probe.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as exc:
        print(f"  [FAILED] Could not access video: {exc}")
        return False
    except Exception as exc:
        print(f"  [FAILED] Unexpected error while fetching video info: {exc}")
        return False

    title = info.get("title", "untitled")
    final_path = build_output_path(output_dir, title, overwrite)
    output_template = str(final_path.with_suffix(""))

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": f"{output_template}.%(ext)s",
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": bitrate,
            }
        ],
    }

    print(f"  Downloading: {title}")
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError as exc:
        print(f"  [FAILED] Download or conversion failed: {exc}")
        return False
    except Exception as exc:
        print(f"  [FAILED] Unexpected error: {exc}")
        return False

    print(f"  [SUCCESS] Saved to: {final_path}")
    return True


def process_batch_file(file_path: Path, bitrate: str, output_dir: Path, overwrite: bool) -> None:
    """Read one YouTube URL per line and continue if individual items fail."""
    if not file_path.exists():
        print(f"Error: link file not found: {file_path}")
        sys.exit(1)

    urls = [
        line.strip()
        for line in file_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    if not urls:
        print(f"Error: no valid URLs found in {file_path}")
        sys.exit(1)

    success_count = 0
    for index, url in enumerate(urls, start=1):
        print(f"\n[{index}/{len(urls)}] Processing URL: {url}")
        if download_and_convert(url, bitrate, output_dir, overwrite):
            success_count += 1

    print(f"\nBatch complete: {success_count}/{len(urls)} downloads succeeded.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download YouTube audio and convert it to MP3.")
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--url", help="A single YouTube URL to convert.")
    source_group.add_argument("--file", help="A text file containing one YouTube URL per line.")
    parser.add_argument("--bitrate", default="192", choices=VALID_BITRATES, help="MP3 bitrate in kbps.")
    parser.add_argument("--output", default="output", help="Output folder. Default: output")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing files.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not check_ffmpeg_installed():
        print("Error: FFmpeg was not found on your system PATH.")
        print("Install FFmpeg before running this tool (see README.md).")
        sys.exit(1)

    output_dir = Path(args.output)
    if args.url:
        print(f"\nProcessing URL: {args.url}")
        download_and_convert(args.url, args.bitrate, output_dir, args.overwrite)
    else:
        process_batch_file(Path(args.file), args.bitrate, output_dir, args.overwrite)


if __name__ == "__main__":
    main()
