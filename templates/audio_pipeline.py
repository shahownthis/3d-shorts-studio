import argparse
import asyncio
import json
import subprocess
import edge_tts
from faster_whisper import WhisperModel

DEFAULT_VOICE = "en-US-AndrewNeural"  # Calm, matter-of-fact narrator

async def generate_voice(text, out_mp3, voice=DEFAULT_VOICE):
    communicate = edge_tts.Communicate(text, voice=voice, rate="+0%")
    await communicate.save(out_mp3)

def generate_captions(audio_mp3, out_json, chunk_size=3):
    """Extracts word-level timestamps and groups them into 2–4 word pops."""
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(audio_mp3, word_timestamps=True)

    words = []
    for seg in segments:
        for w in seg.words:
            words.append({"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})

    chunks = []
    for i in range(0, len(words), chunk_size):
        group = words[i:i + chunk_size]
        chunks.append({
            "text": " ".join(w["word"] for w in group),
            "start": group[0]["start"],
            "end": group[-1]["end"],
            "words": group
        })

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(chunks, f, indent=2)

def mix_final_video(video_in, voice_mp3, music_mp3, out_mp4):
    """3-layer FFmpeg assembly: Video + Loudnorm Voice + -20dB Ducked Music."""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_in,
        "-i", voice_mp3,
        "-stream_loop", "-1", "-i", music_mp3,
        "-filter_complex",
        "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[v];"
        "[2:a]volume=-20dB[m];"
        "[v][m]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        out_mp4
    ]
    subprocess.run(cmd, check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["voice", "mix"], required=True)
    parser.add_argument("--text-file", help="Plain text script file")
    parser.add_argument("--voice-out", default="voice.mp3")
    parser.add_argument("--captions-out", default="captions.json")
    parser.add_argument("--video-in", help="Rendered 9:16 silent video")
    parser.add_argument("--music-in", help="Background music track")
    parser.add_argument("--out-mp4", default="final_short.mp4")
    args = parser.parse_args()

    if args.mode == "voice":
        with open(args.text_file, "r", encoding="utf-8") as f:
            script_text = f.read().strip()
        asyncio.run(generate_voice(script_text, args.voice_out))
        generate_captions(args.voice_out, args.captions_out)
    elif args.mode == "mix":
        mix_final_video(args.video_in, args.voice_out, args.music_in, args.out_mp4)
