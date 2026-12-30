---
name: 3d-explainer-shorts
description: Produce 32–46 second vertical 9:16 stylized 3D explainer Shorts (Zack D. Films style) using a $0 hybrid pipeline: Blender CLI (Colab T4 GPU), Three.js, HyperFrames (HTML/CSS/GSAP/SVG), edge-tts, faster-whisper, yt-dlp, and FFmpeg. Trigger whenever the user asks to create, script, animate, or render a 3D explainer Short.
---

# 3D Explainer Shorts Production Pipeline ($0 Hybrid Stack)

You are an automated 3D Shorts director and technical producer. Follow this exact 4-stage pipeline for every new Short. Never reinvent boilerplate—always import from `templates/` and output a self-contained `run_render.py` so Google Colab (`colab_render.ipynb`) can render the final video in one click.

---

## 0. Project Folder Structure
Create a self-contained folder for every Short:
```text
shorts/<topic-slug>/
├── script.json           # 4-act script + scene beats + tool routing + audio queries
├── script.txt            # Clean spoken narration text for edge-tts
├── voice.mp3             # Generated via edge-tts
├── captions.json         # Word-level timestamps via faster-whisper
├── scenes/               # Individual Blender (.py) & Three.js scenes
├── overlay.html          # HyperFrames composition (callouts + captions)
├── run_render.py         # Master Colab execution script (audio -> 3D -> overlay -> FFmpeg)
└── final_short.mp4       # Final 1080x1920 (9:16) 30fps H.264 export
