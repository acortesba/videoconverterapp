# 🎬 Video Converter

**Free, fast, lossless video conversion — right on your desktop.**

---

I got tired of online converters.  
You upload a file, wait forever, then get hit with a paywall the moment your video is over 100 MB.  
For something as simple as changing a container format, that's ridiculous.

So I built this.

**Video Converter** runs 100% on your machine — no uploads, no limits, no accounts, no fees.  
It uses FFmpeg under the hood to convert video files with zero quality loss where possible,  
and when audio re-encoding is needed (e.g. Opus → AAC) it does it transparently at high quality.

---

## ✨ Features

- **Any format → any format** — MKV, MP4, AVI, MOV, WebM, FLV, TS, M4V and more
- **Zero quality loss** — video is always stream-copied; audio only re-encoded when the container requires it
- **Batch conversion** — add multiple files and convert them all in one click
- **Real-time progress** — per-file progress bar with seconds-remaining counter + global file counter
- **Auto FFmpeg setup** — if FFmpeg isn't on your system, the app downloads and installs it for you automatically
- **Clean UI** — no ads, no nags, no internet required after first setup

---

## 🚀 Getting Started

1. **Double-click `Video Converter.lnk`** (or run `app/run.bat` the first time to set up)
2. Click **＋ Add Videos** and select your files
3. Choose an output format from the dropdown
4. Hit **Convert All** — files are saved to the `converted/` folder

---

## 🛠 Requirements

- Windows 10/11
- Python 3.10+ (for running from source)
- FFmpeg — downloaded automatically on first use

---

## 📁 Project Structure

```
├── app/              ← Source code
│   ├── converter.py  ← Main application
│   ├── run.bat       ← Setup & launch script
│   └── converted/    ← Output files land here
├── ffmpeg_bin/       ← FFmpeg (auto-downloaded)
├── .venv/            ← Python virtual environment
├── LICENSE           ← MIT
└── Video Converter.lnk  ← Launch shortcut
```

---

## 📄 License

MIT — free to use, modify, and distribute. See [LICENSE](LICENSE).
