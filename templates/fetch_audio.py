import argparse
import os
import re
import subprocess

def sanitize(name):
    return re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")

def fetch_audio(query, category="music", max_duration=180):
    """Automatically searches and downloads royalty-free audio via yt-dlp."""
    folder = f"assets/{category}"
    os.makedirs(folder, exist_ok=True)
    slug = sanitize(query)
    out_path = os.path.join(folder, f"{slug}.mp3")

    # Return cached file if already downloaded
    if os.path.exists(out_path):
        print(f"Using cached {category}: {out_path}")
        return out_path

    suffix = "no copyright instrumental background music" if category == "music" else "sound effect no copyright"
    search_term = f"ytsearch1:{query} {suffix}"

    cmd = [
        "yt-dlp",
        search_term,
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "--match-filter", f"duration < {max_duration}",
        "--no-playlist",
        "-o", os.path.join(folder, f"{slug}.%(ext)s"),
    ]

    try:
        subprocess.run(cmd, check=True)
        if os.path.exists(out_path):
            print(f"Downloaded {category}: {out_path}")
            return out_path
    except Exception as e:
        print(f"Download failed ({e}), generating fallback...")

    # Fallback: safe procedural FFmpeg audio so the pipeline never crashes
    fallback_filter = "sine=frequency=55:duration=10,volume=0.15" if category == "music" else "sine=frequency=65:duration=0.25,afade=t=out:st=0.05:d=0.2"
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", fallback_filter,
        "-ar", "44100", "-ac", "2", out_path
    ], check=True)
    print(f"Generated fallback {category}: {out_path}")
    return out_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True, help="Mood or SFX description")
    parser.add_argument("--type", choices=["music", "sfx"], default="music")
    args = parser.parse_args()
    fetch_audio(args.query, category=args.type)
