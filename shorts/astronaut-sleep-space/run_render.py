import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHORT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SHORT_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def normalize_word(w):
    return re.sub(r"[^a-z0-9]+", "", w.lower())


def probe_duration(media_path):
    """Returns duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


def align_beat_timings(scenes, captions_chunks, total_duration):
    """Aligns scene start/end timestamps against whisper word timestamps."""
    words = []
    for chunk in captions_chunks:
        for w in chunk.get("words", []):
            nw = normalize_word(w.get("word", ""))
            if nw:
                words.append({"norm": nw, "start": float(w["start"]), "end": float(w["end"])})

    target_sum = sum(float(s["duration_sec"]) for s in scenes)
    scale = total_duration / target_sum if target_sum > 0 else 1.0

    # Locate each scene's start phrase monotonically in word list
    found_starts = []
    cursor = 0
    for idx, sc in enumerate(scenes):
        if idx == 0:
            found_starts.append(0.0)
            continue
        phrase_tokens = [normalize_word(t) for t in sc.get("start_phrase", "").split() if normalize_word(t)]
        matched = None
        if phrase_tokens and words:
            n = len(phrase_tokens)
            for i in range(cursor, max(cursor, len(words) - n + 1)):
                if all(words[i + k]["norm"] == phrase_tokens[k] for k in range(n)):
                    matched = max(0.0, words[i]["start"])
                    cursor = i + 1
                    break
        found_starts.append(matched)

    # Fill any unmatched start times proportionally
    timings = []
    raw_starts = []
    running = 0.0
    for idx, sc in enumerate(scenes):
        planned_dur = float(sc["duration_sec"]) * scale
        st = found_starts[idx]
        if st is None or st <= (raw_starts[-1] + 0.5 if raw_starts else -1.0):
            st = running
        raw_starts.append(round(st, 3))
        running = st + planned_dur

    for idx, sc in enumerate(scenes):
        start = raw_starts[idx]
        end = raw_starts[idx + 1] if idx + 1 < len(scenes) else round(total_duration, 3)
        if end <= start + 0.5:
            end = round(start + max(1.0, float(sc["duration_sec"]) * scale), 3)
        timings.append({
            "id": sc["id"],
            "act": sc.get("act", ""),
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(end - start, 3),
            "callout": sc.get("callout", {}),
        })

    # Clamp final beat end cleanly to total_duration
    if timings:
        timings[-1]["end"] = round(max(timings[-1]["start"] + 1.0, total_duration), 3)
        timings[-1]["duration"] = round(timings[-1]["end"] - timings[-1]["start"], 3)
    return timings


def build_default_timings(scenes):
    timings = []
    t = 0.0
    for sc in scenes:
        dur = float(sc["duration_sec"])
        timings.append({
            "id": sc["id"],
            "act": sc.get("act", ""),
            "start": round(t, 3),
            "end": round(t + dur, 3),
            "duration": round(dur, 3),
            "callout": sc.get("callout", {}),
        })
        t += dur
    return timings


def run_dry_run(config, script_text):
    print("=== DRY RUN: astronaut-sleep-space 3D Explainer Short ===")
    scenes_dir = SHORT_DIR / "scenes"
    overlay_html = SHORT_DIR / "overlay.html"
    required_files = [
        SHORT_DIR / "script.json",
        SHORT_DIR / "script.txt",
        overlay_html,
        scenes_dir / "space_props.py",
        REPO_ROOT / "templates" / "blender_base.py",
        REPO_ROOT / "templates" / "character_rig.py",
        REPO_ROOT / "templates" / "audio_pipeline.py",
        REPO_ROOT / "templates" / "fetch_audio.py",
        REPO_ROOT / "templates" / "hyperframes_base.html",
    ]
    for sc in config["scenes"]:
        required_files.append(SHORT_DIR / sc["script"])

    missing = [str(p) for p in required_files if not p.exists()]
    if missing:
        print("ERROR: Missing required files:")
        for m in missing:
            print(f"  - {m}")
        sys.exit(1)

    words = script_text.split()
    timings = build_default_timings(config["scenes"])
    print(f"Title: {config['title']} ({config['topic_slug']})")
    print(f"Resolution: {config['resolution'][0]}x{config['resolution'][1]} @ {config['fps']}fps")
    print(f"Narration words: {len(words)} | Target duration: {config['target_duration_sec']}s")
    print(f"Voice: {config['voice']}")
    print("\nStage 1 — Voice & Captions:")
    print(f"  edge-tts ({config['voice']}) -> {SHORT_DIR / 'voice.mp3'}")
    print(f"  faster-whisper (base/int8) -> {SHORT_DIR / 'captions.json'}")
    print(f"  beat alignment -> {SHORT_DIR / 'beat_timings.json'}")
    print("\nStage 2 — Music & SFX (cached under assets/):")
    print(f"  music: {config['audio']['music_query']}")
    for sfx in config["audio"]["sfx"]:
        print(f"  sfx beat {sfx['beat_index']} @{sfx['offset_pct']:.2f} ({sfx['volume_db']}dB): {sfx['query']}")
    print("\nStage 3 — Blender 3D Rendering:")
    for sc, bt in zip(config["scenes"], timings):
        scene_py = SHORT_DIR / sc["script"]
        scene_mp4 = scenes_dir / f"{sc['id']}.mp4"
        print(f"  blender -b --python {scene_py} -- --output {scene_mp4} --duration {bt['duration']:.2f}")
    print(f"  ffmpeg concat -> {scenes_dir / 'combined_3d.mp4'}")
    print("\nStage 4 — HyperFrames Overlay Composition:")
    print(f"  {overlay_html} (Playwright Chromium RGBA pipe, Pillow fallback) -> {scenes_dir / 'composited_3d.mp4'}")
    print("\nStage 5 — Final Audio Mix & Export:")
    print(f"  loudnorm voice + -20dB music + timed SFX -> {SHORT_DIR / 'final_short.mp4'}")
    print("\nDRY RUN OK — All files validated and pipeline ready.")


def stage_voice_and_captions(config, script_text):
    from templates.audio_pipeline import generate_voice, generate_captions

    voice_mp3 = SHORT_DIR / "voice.mp3"
    captions_json = SHORT_DIR / "captions.json"
    beat_timings_json = SHORT_DIR / "beat_timings.json"

    print("[Stage 1/5] Generating voiceover via edge-tts...")
    asyncio.run(generate_voice(script_text, str(voice_mp3), voice=config.get("voice", "en-US-AndrewNeural")))

    print("[Stage 1/5] Extracting word-level captions via faster-whisper...")
    generate_captions(str(voice_mp3), str(captions_json), chunk_size=3)

    with open(captions_json, "r", encoding="utf-8") as f:
        captions = json.load(f)

    voice_dur = probe_duration(voice_mp3)
    total_dur = round(voice_dur + 0.30, 3)
    timings = align_beat_timings(config["scenes"], captions, total_dur)

    with open(beat_timings_json, "w", encoding="utf-8") as f:
        json.dump(timings, f, indent=2)

    print(f"  Voice duration: {voice_dur:.2f}s | Video target: {total_dur:.2f}s")
    for bt in timings:
        print(f"  - {bt['id']}: {bt['start']:.2f}s -> {bt['end']:.2f}s ({bt['duration']:.2f}s)")
    return voice_mp3, captions_json, captions, timings, total_dur


def stage_fetch_audio(config):
    from templates.fetch_audio import fetch_audio

    print("[Stage 2/5] Fetching background music and SFX via yt-dlp...")
    orig_cwd = os.getcwd()
    try:
        os.chdir(REPO_ROOT)
        music_rel = fetch_audio(config["audio"]["music_query"], category="music")
        music_path = (REPO_ROOT / music_rel).resolve()

        sfx_entries = []
        for sfx in config["audio"].get("sfx", []):
            sfx_rel = fetch_audio(sfx["query"], category="sfx")
            sfx_entries.append({
                "path": (REPO_ROOT / sfx_rel).resolve(),
                "beat_index": int(sfx["beat_index"]),
                "offset_pct": float(sfx.get("offset_pct", 0.25)),
                "volume_db": float(sfx.get("volume_db", -12.0)),
            })
    finally:
        os.chdir(orig_cwd)
    return music_path, sfx_entries


def stage_render_blender(config, timings, blender_bin, skip_3d=False):
    scenes_dir = SHORT_DIR / "scenes"
    scene_mp4s = []
    combined_mp4 = scenes_dir / "combined_3d.mp4"

    if not skip_3d:
        print("[Stage 3/5] Rendering 3D scenes with Blender...")
        for sc, bt in zip(config["scenes"], timings):
            scene_py = SHORT_DIR / sc["script"]
            out_mp4 = scenes_dir / f"{sc['id']}.mp4"
            cmd = [
                blender_bin, "-b",
                "--python", str(scene_py),
                "--",
                "--output", str(out_mp4),
                "--duration", f"{bt['duration']:.3f}",
            ]
            print(f"  Rendering {sc['id']} ({bt['duration']:.2f}s)...")
            subprocess.run(cmd, check=True)
            scene_mp4s.append(out_mp4)
    else:
        print("[Stage 3/5] --skip-3d specified; reusing existing scene MP4s...")
        for sc in config["scenes"]:
            out_mp4 = scenes_dir / f"{sc['id']}.mp4"
            if not out_mp4.exists():
                raise FileNotFoundError(f"Missing rendered scene clip for --skip-3d: {out_mp4}")
            scene_mp4s.append(out_mp4)

    concat_list = scenes_dir / "concat_list.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for mp4 in scene_mp4s:
            safe_path = str(mp4.resolve()).replace("'", "'\\''")
            f.write(f"file '{safe_path}'\n")

    print(f"  Concatenating {len(scene_mp4s)} clips -> {combined_mp4}")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            "-r", str(config.get("fps", 30)),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-an",
            str(combined_mp4),
        ],
        check=True,
    )
    return combined_mp4


def _composite_with_playwright(combined_mp4, composited_mp4, overlay_html, captions, timings, fps, total_frames):
    from playwright.sync_api import sync_playwright

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", str(combined_mp4),
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
        "-map", "[vout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-r", str(fps),
        "-an",
        str(composited_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto(overlay_html.resolve().as_uri(), wait_until="load")
            page.evaluate(
                "() => { const v = document.getElementById('stage-bg'); if (v) v.style.display = 'none'; }"
            )
            for f_idx in range(total_frames):
                t = f_idx / float(fps)
                page.evaluate(
                    "([t, c, b]) => window.renderFrameAt(t, c, b)",
                    [t, captions, timings],
                )
                png_bytes = page.screenshot(type="png", omit_background=True)
                proc.stdin.write(png_bytes)
            browser.close()
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg overlay pipe exited with {ret}")
    except Exception:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        proc.kill()
        proc.wait()
        raise


def _load_pil_font(size):
    from PIL import ImageFont

    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _composite_with_pillow(combined_mp4, composited_mp4, captions, timings, fps, total_frames):
    from io import BytesIO
    from PIL import Image, ImageDraw

    font_hud = _load_pil_font(26)
    font_badge = _load_pil_font(44)
    font_sub = _load_pil_font(28)
    font_cap = _load_pil_font(64)

    color_map = {
        "yellow": (250, 204, 21, 255),
        "red": (239, 68, 68, 255),
        "blue": (96, 165, 250, 255),
        "green": (34, 197, 94, 255),
    }

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", str(combined_mp4),
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
        "-map", "[vout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-r", str(fps),
        "-an",
        str(composited_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    try:
        for f_idx in range(total_frames):
            t = f_idx / float(fps)
            img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Top HUD pill
            draw.rounded_rectangle([240, 108, 840, 166], radius=29, fill=(8, 14, 28, 185), outline=(148, 197, 255, 110), width=3)
            draw.ellipse([268, 128, 284, 144], fill=(56, 189, 248, 255))
            draw.text((555, 137), "ISS ORBIT  •  408 KM  •  0.00 G", font=font_hud, fill=(255, 255, 255, 245), anchor="mm")

            # Active beat callout badge
            beat_idx = 0
            for idx, bt in enumerate(timings):
                if bt["start"] <= t < bt["end"]:
                    beat_idx = idx
                    break
                if idx == len(timings) - 1 and t >= bt["end"]:
                    beat_idx = idx
            bt = timings[beat_idx]
            callout = bt.get("callout", {})
            pct = (t - bt["start"]) / max(0.1, bt["duration"])
            title = callout.get("title", "")
            subtitle = callout.get("subtitle", "")
            col = color_map.get(callout.get("color", "yellow"), (250, 204, 21, 255))
            if beat_idx == 0 and 0.70 <= pct <= 0.94:
                title = "IMPACT DETECTED"
                subtitle = "UNSECURED COLLISION"
                col = color_map["red"]
            if title:
                draw.rounded_rectangle([180, 228, 900, 316], radius=18, fill=(10, 14, 24, 210), outline=col, width=4)
                draw.text((540, 272), title, font=font_badge, fill=col, anchor="mm")
            if subtitle:
                draw.rounded_rectangle([270, 332, 810, 386], radius=27, fill=(10, 14, 24, 195), outline=(255, 255, 255, 70), width=2)
                draw.text((540, 359), subtitle, font=font_sub, fill=(241, 245, 249, 255), anchor="mm")

            # Active caption chunk
            active = next((c for c in captions if c["start"] <= t <= c["end"]), None)
            if active:
                txt = active.get("text", "")
                draw.text((543, 1653), txt, font=font_cap, fill=(0, 0, 0, 220), anchor="mm")
                draw.text((540, 1650), txt, font=font_cap, fill=(255, 255, 255, 255), anchor="mm")

            buf = BytesIO()
            img.save(buf, format="PNG")
            proc.stdin.write(buf.getvalue())

        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg Pillow overlay pipe exited with {ret}")
    except Exception:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        proc.kill()
        proc.wait()
        raise


def stage_composite_overlay(config, combined_mp4, captions, timings):
    fps = int(config.get("fps", 30))
    overlay_html = SHORT_DIR / "overlay.html"
    composited_mp4 = SHORT_DIR / "scenes" / "composited_3d.mp4"
    video_dur = probe_duration(combined_mp4)
    total_frames = max(1, int(round(video_dur * fps)))

    print(f"[Stage 4/5] Compositing HyperFrames overlay ({total_frames} frames)...")
    try:
        _composite_with_playwright(
            combined_mp4, composited_mp4, overlay_html, captions, timings, fps, total_frames
        )
        print("  Composited via Playwright Chromium.")
    except Exception as exc:
        print(f"  Playwright render unavailable ({exc}); falling back to Pillow RGBA overlay...")
        _composite_with_pillow(
            combined_mp4, composited_mp4, captions, timings, fps, total_frames
        )
        print("  Composited via Pillow fallback.")
    return composited_mp4


def stage_mix_final(composited_mp4, voice_mp3, music_mp3, sfx_entries, timings):
    from templates.audio_pipeline import mix_final_video

    base_mix_mp4 = SHORT_DIR / "scenes" / "base_mix.mp4"
    final_mp4 = SHORT_DIR / "final_short.mp4"

    print("[Stage 5/5] Mixing loudnorm voice + -20dB music...")
    mix_final_video(str(composited_mp4), str(voice_mp3), str(music_mp3), str(base_mix_mp4))

    valid_sfx = [s for s in sfx_entries if s["path"].exists() and 0 <= s["beat_index"] < len(timings)]
    if not valid_sfx:
        shutil.copyfile(base_mix_mp4, final_mp4)
        return final_mp4

    print(f"[Stage 5/5] Layering {len(valid_sfx)} timed SFX clips...")
    cmd = ["ffmpeg", "-y", "-i", str(base_mix_mp4)]
    filters = []
    mix_inputs = ["[0:a]"]
    for idx, sfx in enumerate(valid_sfx, start=1):
        cmd.extend(["-i", str(sfx["path"])])
        bt = timings[sfx["beat_index"]]
        delay_ms = max(0, int((bt["start"] + sfx["offset_pct"] * bt["duration"]) * 1000))
        vol_db = sfx["volume_db"]
        filters.append(f"[{idx}:a]volume={vol_db}dB,adelay={delay_ms}|{delay_ms}[s{idx}]")
        mix_inputs.append(f"[s{idx}]")

    filters.append(
        f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0[aout]"
    )
    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(final_mp4),
    ])

    try:
        subprocess.run(cmd, check=True)
    except Exception as exc:
        print(f"  SFX layer failed ({exc}); using base voice+music mix.")
        shutil.copyfile(base_mix_mp4, final_mp4)

    return final_mp4


def main():
    parser = argparse.ArgumentParser(description="Master render pipeline for astronaut-sleep-space 3D Short")
    parser.add_argument("--blender-bin", default="blender", help="Path to Blender executable")
    parser.add_argument("--skip-3d", action="store_true", help="Reuse existing scene MP4s instead of re-running Blender")
    parser.add_argument("--dry-run", action="store_true", help="Validate files and print planned commands only")
    args = parser.parse_args()

    with open(SHORT_DIR / "script.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    with open(SHORT_DIR / "script.txt", "r", encoding="utf-8") as f:
        script_text = f.read().strip()

    if args.dry_run:
        run_dry_run(config, script_text)
        return

    voice_mp3, _captions_json, captions, timings, _total_dur = stage_voice_and_captions(config, script_text)
    music_mp3, sfx_entries = stage_fetch_audio(config)
    combined_mp4 = stage_render_blender(config, timings, args.blender_bin, skip_3d=args.skip_3d)
    composited_mp4 = stage_composite_overlay(config, combined_mp4, captions, timings)
    final_mp4 = stage_mix_final(composited_mp4, voice_mp3, music_mp3, sfx_entries, timings)

    final_dur = probe_duration(final_mp4)
    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"\nDONE! Final Short exported: {final_mp4}")
    print(f"Duration: {final_dur:.2f}s | Size: {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
