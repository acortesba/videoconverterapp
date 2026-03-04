"""
Universal Video Converter  v1.4.0
Premium Liquid Glass desktop app — convert any video to any format via FFmpeg.
Supports: MKV, MP4, AVI, MOV, WebM, FLV, TS, M4V and more.
"""

import math
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox

# ── Fix Windows taskbar icon (must run BEFORE Tk is imported/created) ─────────
if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "VideoConverter.Liquid.App.1"
        )
    except Exception:
        pass

import customtkinter as ctk

# ─── Paths ────────────────────────────────────────────────────────────────────

HERE      = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
PROJ_ROOT = HERE.parent          # converterapp/ (one level above app/)

FFMPEG_DIR  = PROJ_ROOT / "ffmpeg_bin"   # root-level, shared
FFMPEG_EXE  = FFMPEG_DIR / "ffmpeg.exe"
FFPROBE_EXE = FFMPEG_DIR / "ffprobe.exe"
ICON_PATH   = HERE / "app_icon.ico"      # inside app/
OUTPUT_DIR  = PROJ_ROOT / "converted"    # root-level output

# ─── Theme ────────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG_VOID        = "#050a0e"
BG_OUTER_GLASS = "#0a1218"
BG_INNER_GLASS = "#0d171f"
BG_CARD        = "#101e28"
BG_FILE_ROW    = "#0b151d"
BG_FILE_HOVER  = "#122530"

ACCENT_GREEN   = "#1aefa8"
ACCENT_CYAN    = "#22d3ee"
ACCENT_TEAL    = "#14b8a6"
ACCENT_EMERALD = "#10e080"
GLOW_A         = "#0d9488"
GLOW_B         = "#22d3ee"

TEXT_WHITE     = "#e6f1f8"
TEXT_SOFT      = "#a0bfcf"
TEXT_DIM       = "#5a7a8a"

SUCCESS        = "#34d399"
ERROR          = "#f87171"
WARNING_COL    = "#fbbf24"

BORDER_GLASS   = "#1a3040"
BORDER_SUBTLE  = "#15252f"


# ─── Format / Codec Profiles ─────────────────────────────────────────────────

# Supported output formats
OUTPUT_FORMATS = ["MP4", "MKV", "AVI", "MOV", "WebM", "FLV", "TS", "M4V"]

# Per-container FFmpeg codec profiles
# vargs: video codec args  |  acodecs_ok: set of safe audio codecs (* = anything)
# afallback: audio args when codec is incompatible
CONTAINER_PROFILES: dict[str, dict] = {
    "mp4":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"aac", "mp3", "ac3", "eac3", "dts", "alac", "mp2"},
                 afallback=["-c:a", "aac", "-b:a", "192k"]),
    "mkv":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok="*",
                 afallback=None),
    "avi":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"mp3", "ac3", "pcm_s16le"},
                 afallback=["-c:a", "libmp3lame", "-b:a", "192k"]),
    "mov":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"aac", "alac", "mp3", "pcm_s16le"},
                 afallback=["-c:a", "aac", "-b:a", "192k"]),
    "webm": dict(vargs=["-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0"],
                 acodecs_ok={"opus", "vorbis"},
                 afallback=["-c:a", "libopus", "-b:a", "128k"]),
    "flv":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"aac", "mp3"},
                 afallback=["-c:a", "aac", "-b:a", "192k"]),
    "ts":   dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"aac", "mp3", "ac3"},
                 afallback=["-c:a", "aac", "-b:a", "192k"]),
    "m4v":  dict(vargs=["-c:v", "copy"],
                 acodecs_ok={"aac", "alac"},
                 afallback=["-c:a", "aac", "-b:a", "192k"]),
}

# All accepted input video extensions
INPUT_EXTENSIONS = (
    "*.mkv *.mp4 *.avi *.mov *.wmv *.webm *.flv "
    "*.ts *.m2ts *.mts *.m4v *.3gp *.ogv *.vob *.divx"
)


# ─── FFmpeg Helpers ───────────────────────────────────────────────────────────

FFMPEG_URL = (
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-gpl.zip"
)


def _find_ffmpeg() -> str | None:
    # Check app/ffmpeg_bin/ then root/ffmpeg_bin/ (legacy), then PATH
    for candidate_dir in (FFMPEG_DIR, HERE / "ffmpeg_bin"):
        exe = candidate_dir / "ffmpeg.exe"
        if exe.exists():
            return str(exe)
    return shutil.which("ffmpeg")


def _run_hidden(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.run(cmd, creationflags=flags, **kw)


def check_ffmpeg() -> str | None:
    path = _find_ffmpeg()
    if not path:
        return None
    try:
        _run_hidden([path, "-version"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return path
    except Exception:
        return None


def download_ffmpeg(progress_cb=None) -> bool:
    try:
        FFMPEG_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = FFMPEG_DIR / "ffmpeg_dl.zip"

        def _hook(count, block, total):
            if progress_cb and total > 0:
                progress_cb(min(count * block / total * 0.85, 0.85),
                            "Downloading FFmpeg…")

        if progress_cb:
            progress_cb(0.0, "Connecting to FFmpeg server…")
        urllib.request.urlretrieve(FFMPEG_URL, zip_path, reporthook=_hook)

        if progress_cb:
            progress_cb(0.88, "Extracting FFmpeg…")

        with zipfile.ZipFile(zip_path, "r") as z:
            for member in z.namelist():
                base = Path(member).name
                if base in ("ffmpeg.exe", "ffprobe.exe"):
                    (FFMPEG_DIR / base).write_bytes(z.read(member))

        zip_path.unlink(missing_ok=True)
        if progress_cb:
            progress_cb(1.0, "✓ FFmpeg installed!")
        return True
    except Exception as exc:
        if progress_cb:
            progress_cb(0.0, f"Download failed: {exc}")
        return False


# ─── Color Utilities ─────────────────────────────────────────────────────────

def lerp_color(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def human_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


# ─── GlowFrame ───────────────────────────────────────────────────────────────

class GlowFrame(ctk.CTkFrame):
    def __init__(self, master, **kw):
        kw.setdefault("corner_radius", 24)
        kw.setdefault("border_width", 2)
        kw.setdefault("border_color", GLOW_A)
        kw.setdefault("fg_color", BG_OUTER_GLASS)
        super().__init__(master, **kw)
        self._phase = 0.0
        self._tick()

    def _tick(self):
        self._phase += 0.018
        t = (math.sin(self._phase) + 1) / 2
        try:
            self.configure(border_color=lerp_color(GLOW_A, GLOW_B, t))
        except Exception:
            return
        self.after(45, self._tick)


# ─── GlassButton ─────────────────────────────────────────────────────────────

class GlassButton(ctk.CTkButton):
    def __init__(self, master, accent=ACCENT_TEAL, accent_hover=ACCENT_CYAN, **kw):
        self._c0, self._c1 = accent, accent_hover
        self._t = 0.0
        self._hovering = False
        self._running = False
        kw.setdefault("fg_color", accent)
        kw.setdefault("hover_color", accent_hover)
        kw.setdefault("text_color", BG_VOID)
        kw.setdefault("corner_radius", 14)
        kw.setdefault("font", ctk.CTkFont(family="Segoe UI", size=14, weight="bold"))
        super().__init__(master, **kw)
        self.bind("<Enter>", lambda _: self._set_hover(True))
        self.bind("<Leave>", lambda _: self._set_hover(False))

    def _set_hover(self, state):
        self._hovering = state
        if not self._running:
            self._running = True
            self._animate()

    def _animate(self):
        target = 1.0 if self._hovering else 0.0
        diff = target - self._t
        if abs(diff) < 0.015:
            self._t = target
            if target == 0.0:
                self._running = False
                return
        else:
            self._t += diff * 0.16
        try:
            self.configure(fg_color=lerp_color(self._c0, self._c1, self._t))
        except Exception:
            return
        self.after(16, self._animate)


# ─── FileRow ─────────────────────────────────────────────────────────────────

class FileRow(ctk.CTkFrame):
    """File entry row. Call mark_done(path) / mark_error() after conversion."""

    def __init__(self, master, filepath: str, on_remove, delay_ms: int = 0, **kw):
        kw.setdefault("fg_color", BG_VOID)
        kw.setdefault("corner_radius", 12)
        kw.setdefault("height", 50)
        super().__init__(master, **kw)
        self.pack_propagate(False)
        self._output_path: str | None = None

        ext  = Path(filepath).suffix.upper().lstrip(".")
        name = os.path.basename(filepath)
        size = human_size(os.path.getsize(filepath)) if os.path.exists(filepath) else ""

        # Status dot
        self._dot = ctk.CTkLabel(
            self, text="●", font=ctk.CTkFont(size=8),
            text_color=ACCENT_GREEN, width=18,
        )
        self._dot.pack(side="left", padx=(12, 0))

        # Format badge
        ctk.CTkLabel(
            self, text=ext,
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color=ACCENT_CYAN,
            fg_color=BG_CARD, corner_radius=5, width=38,
        ).pack(side="left", padx=(4, 0))

        # Filename
        ctk.CTkLabel(
            self, text=name,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=TEXT_WHITE, anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))

        # Size badge
        ctk.CTkLabel(
            self, text=size,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_DIM, fg_color=BG_CARD, corner_radius=6, width=70,
        ).pack(side="right", padx=(0, 8))

        # Remove button
        self._btn_remove = ctk.CTkButton(
            self, text="✕", width=30, height=28,
            fg_color="transparent", hover_color=ERROR,
            text_color=TEXT_DIM, corner_radius=8,
            font=ctk.CTkFont(size=13),
            command=lambda: on_remove(filepath),
        )
        self._btn_remove.pack(side="right", padx=(0, 4))

        # Folder button (shown after conversion)
        self._btn_folder = ctk.CTkButton(
            self, text="📁", width=34, height=28,
            fg_color=BG_CARD, hover_color=ACCENT_TEAL,
            text_color=ACCENT_CYAN, corner_radius=8,
            font=ctk.CTkFont(size=14),
            command=self._open_folder,
        )

        self.bind("<Enter>", lambda _: self.configure(fg_color=BG_FILE_HOVER))
        self.bind("<Leave>", lambda _: self.configure(fg_color=BG_FILE_ROW))

        self._alpha = 0.0
        self.after(delay_ms, self._fade_in)

    def _fade_in(self):
        if self._alpha < 0.98:
            self._alpha += 0.12
            try:
                self.configure(fg_color=lerp_color(BG_VOID, BG_FILE_ROW, min(self._alpha, 1.0)))
            except Exception:
                return
            self.after(20, self._fade_in)
        else:
            try:
                self.configure(fg_color=BG_FILE_ROW)
            except Exception:
                pass

    def mark_done(self, output_path: str):
        self._output_path = output_path
        self._btn_remove.pack_forget()
        self._btn_folder.pack(side="right", padx=(0, 4))
        self._dot.configure(text="✓", text_color=SUCCESS,
                            font=ctk.CTkFont(size=9, weight="bold"))

    def mark_error(self):
        self._dot.configure(text="✕", text_color=ERROR,
                            font=ctk.CTkFont(size=9, weight="bold"))

    def _open_folder(self):
        folder = str(Path(self._output_path).parent) if self._output_path else str(OUTPUT_DIR)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)


# ─── Main Application ─────────────────────────────────────────────────────────

class ConverterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Video Converter")
        self.geometry("820x700")
        self.minsize(680, 580)
        self.configure(fg_color=BG_VOID)

        # Apply icon — iconbitmap works after AppUserModelID is set
        if ICON_PATH.exists():
            try:
                self.iconbitmap(str(ICON_PATH))
            except Exception:
                pass

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        self.files: list[str] = []
        self._file_rows: dict[str, FileRow] = {}
        self._converting = False
        self._installing_ffmpeg = False
        self._title_phase = 0.0
        self._pulse_phase = 0.0
        self._ffmpeg_path: str | None = None

        self._build_ui()
        self.after(300, self._ensure_ffmpeg)

    # ── FFmpeg ────────────────────────────────────────────────────────────────

    def _ensure_ffmpeg(self):
        path = check_ffmpeg()
        if path:
            self._ffmpeg_path = path
            self._set_ffmpeg_status(True)
        else:
            self._set_ffmpeg_status(False)
            self._switch_btn_to_install()

    def _set_ffmpeg_status(self, ok: bool):
        self._lbl_ffmpeg.configure(
            text="● FFmpeg  ready" if ok else "⚠ FFmpeg missing",
            text_color=SUCCESS if ok else WARNING_COL,
        )

    def _switch_btn_to_install(self):
        self.btn_convert.configure(
            text="⬇  Install FFmpeg",
            fg_color=WARNING_COL, hover_color="#f59e0b",
            command=self._inline_install_ffmpeg,
        )

    def _switch_btn_to_convert(self):
        self.btn_convert.configure(
            text="Convert All",
            fg_color=ACCENT_TEAL, hover_color=ACCENT_EMERALD,
            command=self._start_conversion,
        )

    def _inline_install_ffmpeg(self):
        if self._installing_ffmpeg:
            return
        self._installing_ffmpeg = True
        self.btn_convert.configure(state="disabled", text="Downloading…")
        self.btn_select.configure(state="disabled")
        self.progress.configure(progress_color=WARNING_COL)
        threading.Thread(target=self._do_inline_install, daemon=True).start()

    def _do_inline_install(self):
        ok = download_ffmpeg(progress_cb=self._install_progress_cb)
        self.after(0, self._install_done, ok)

    def _install_progress_cb(self, ratio: float, label: str):
        self.after(0, lambda: (
            self.progress.set(ratio),
            self.lbl_status.configure(text=label, text_color=TEXT_WHITE),
        ))

    def _install_done(self, ok: bool):
        self._installing_ffmpeg = False
        self.btn_select.configure(state="normal")
        if ok and (path := check_ffmpeg()):
            self._ffmpeg_path = path
            self._set_ffmpeg_status(True)
            self.progress.configure(progress_color=SUCCESS)
            self.lbl_status.configure(text="✓ FFmpeg ready — select files to convert",
                                      text_color=SUCCESS)
            self._switch_btn_to_convert()
            self.after(3000, lambda: (
                self.progress.set(0),
                self.lbl_status.configure(text="Ready", text_color=TEXT_DIM),
                self.progress.configure(progress_color=ACCENT_TEAL),
            ))
        else:
            self.progress.configure(progress_color=ERROR)
            self.lbl_status.configure(
                text="Download failed. Check your connection and try again.",
                text_color=ERROR)
            self.btn_convert.configure(state="normal")

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=40, pady=(34, 0))

        title_col = ctk.CTkFrame(hdr, fg_color="transparent")
        title_col.pack(side="left")

        self._lbl_title = ctk.CTkLabel(
            title_col, text="Video Converter",
            font=ctk.CTkFont(family="Segoe UI", size=30, weight="bold"),
            text_color=ACCENT_GREEN,
        )
        self._lbl_title.pack(anchor="w")

        ctk.CTkLabel(
            title_col, text="Universal format converter  ·  Zero quality loss",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=TEXT_DIM,
        ).pack(anchor="w", pady=(2, 0))

        self._animate_title()

        # Right: FFmpeg badge + View Files
        hdr_right = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_right.pack(side="right", anchor="n", pady=(4, 0))

        self._lbl_ffmpeg = ctk.CTkLabel(
            hdr_right, text="● Checking FFmpeg…",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_DIM,
        )
        self._lbl_ffmpeg.pack(anchor="e")

        ctk.CTkButton(
            hdr_right, text="📂  View Files",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=BG_CARD, hover_color=BORDER_GLASS,
            text_color=ACCENT_CYAN,
            border_width=1, border_color=BORDER_GLASS,
            corner_radius=10, height=32, width=120,
            command=self._open_output_dir,
        ).pack(anchor="e", pady=(6, 0))

        # Glow card
        self.glass_outer = GlowFrame(self)
        self.glass_outer.pack(fill="both", expand=True, padx=40, pady=24)

        self.glass_inner = ctk.CTkFrame(
            self.glass_outer, fg_color=BG_INNER_GLASS,
            corner_radius=18, border_width=1, border_color=BORDER_SUBTLE,
        )
        self.glass_inner.pack(fill="both", expand=True, padx=10, pady=10)

        # Action bar
        actions = ctk.CTkFrame(self.glass_inner, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(18, 8))

        self.btn_select = GlassButton(
            actions, text="＋  Add Videos",
            accent=ACCENT_TEAL, accent_hover=ACCENT_GREEN,
            height=44, command=self._select_files,
        )
        self.btn_select.pack(side="left")

        self.btn_clear = ctk.CTkButton(
            actions, text="Clear",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            fg_color="transparent", hover_color=BG_CARD,
            text_color=TEXT_DIM, border_width=1, border_color=BORDER_GLASS,
            corner_radius=12, height=40, width=80,
            command=self._clear_files,
        )
        self.btn_clear.pack(side="left", padx=(10, 0))

        # Output format selector
        ctk.CTkLabel(
            actions, text="→",
            font=ctk.CTkFont(family="Segoe UI", size=16),
            text_color=TEXT_DIM,
        ).pack(side="left", padx=(14, 4))

        self._fmt_var = ctk.StringVar(value="MP4")
        self._fmt_menu = ctk.CTkOptionMenu(
            actions,
            variable=self._fmt_var,
            values=OUTPUT_FORMATS,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color=BG_CARD,
            button_color=BORDER_GLASS,
            button_hover_color=ACCENT_TEAL,
            dropdown_fg_color=BG_INNER_GLASS,
            dropdown_hover_color=BORDER_GLASS,
            text_color=ACCENT_CYAN,
            corner_radius=10,
            width=96, height=40,
            command=self._on_format_change,
        )
        self._fmt_menu.pack(side="left")

        self.lbl_count = ctk.CTkLabel(
            actions, text="No files selected",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=TEXT_DIM,
        )
        self.lbl_count.pack(side="right")

        # Separator
        ctk.CTkFrame(self.glass_inner, fg_color=BORDER_GLASS, height=1).pack(
            fill="x", padx=20, pady=(6, 0))

        # File list
        self.file_list = ctk.CTkScrollableFrame(
            self.glass_inner, fg_color=BG_VOID, corner_radius=14)
        self.file_list.pack(fill="both", expand=True, padx=20, pady=(10, 14))
        self._show_placeholder()

        # ── Bottom bar ──────────────────────────────────────────────────────
        bottom = ctk.CTkFrame(self.glass_inner, fg_color="transparent")
        bottom.pack(fill="x", padx=20, pady=(0, 18))

        # Row A: global progress
        row_a = ctk.CTkFrame(bottom, fg_color="transparent")
        row_a.pack(fill="x", pady=(0, 4))

        self._lbl_global = ctk.CTkLabel(
            row_a, text="",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_DIM, anchor="w",
        )
        self._lbl_global.pack(side="left")

        track_g = ctk.CTkFrame(bottom, fg_color=BORDER_SUBTLE, corner_radius=5, height=7)
        track_g.pack(fill="x", pady=(0, 8))
        track_g.pack_propagate(False)
        self.progress = ctk.CTkProgressBar(
            track_g, fg_color=BORDER_SUBTLE, progress_color=ACCENT_TEAL,
            corner_radius=5, height=7)
        self.progress.pack(fill="both", expand=True)
        self.progress.set(0)

        # Row B: per-file progress
        row_b = ctk.CTkFrame(bottom, fg_color="transparent")
        row_b.pack(fill="x", pady=(0, 4))

        self._lbl_file_name = ctk.CTkLabel(
            row_b, text="",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_SOFT, anchor="w",
        )
        self._lbl_file_name.pack(side="left", fill="x", expand=True)

        self._lbl_eta = ctk.CTkLabel(
            row_b, text="",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=ACCENT_CYAN, anchor="e",
        )
        self._lbl_eta.pack(side="right")

        track_f = ctk.CTkFrame(bottom, fg_color=BORDER_SUBTLE, corner_radius=5, height=5)
        track_f.pack(fill="x", pady=(0, 12))
        track_f.pack_propagate(False)
        self._bar_file = ctk.CTkProgressBar(
            track_f, fg_color=BORDER_SUBTLE, progress_color=ACCENT_CYAN,
            corner_radius=5, height=5)
        self._bar_file.pack(fill="both", expand=True)
        self._bar_file.set(0)

        # Row C: status + convert button
        row_c = ctk.CTkFrame(bottom, fg_color="transparent")
        row_c.pack(fill="x")

        self.lbl_status = ctk.CTkLabel(
            row_c, text="Ready",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=TEXT_DIM,
        )
        self.lbl_status.pack(side="left")

        self.btn_convert = GlassButton(
            row_c, text="Convert All",
            accent=ACCENT_TEAL, accent_hover=ACCENT_EMERALD,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            height=46, width=180,
            command=self._start_conversion,
        )
        self.btn_convert.pack(side="right")

    # ── Title animation ───────────────────────────────────────────────────────

    def _animate_title(self):
        self._title_phase += 0.022
        t = (math.sin(self._title_phase) + 1) / 2
        try:
            self._lbl_title.configure(text_color=lerp_color(ACCENT_GREEN, ACCENT_CYAN, t))
        except Exception:
            return
        self.after(45, self._animate_title)

    # ── Format selector ───────────────────────────────────────────────────────

    def _on_format_change(self, _=None):
        """Re-evaluate available formats based on selected files."""
        fmt = self._fmt_var.get().lower()
        # Warn if any selected file already has the output format
        conflicts = [f for f in self.files
                     if Path(f).suffix.lower().lstrip(".") == fmt]
        if conflicts:
            self.lbl_status.configure(
                text=f"⚠  {len(conflicts)} file(s) already in {fmt.upper()} — they will be skipped",
                text_color=WARNING_COL)
        else:
            self.lbl_status.configure(text="Ready", text_color=TEXT_DIM)

    # ── Placeholder ───────────────────────────────────────────────────────────

    def _show_placeholder(self):
        ph = ctk.CTkFrame(self.file_list, fg_color="transparent")
        ph.pack(fill="both", expand=True, pady=44)
        ctk.CTkLabel(ph, text="🎬", font=ctk.CTkFont(size=40)).pack()
        ctk.CTkLabel(ph, text="Add any video files to get started",
                     font=ctk.CTkFont(family="Segoe UI", size=14),
                     text_color=TEXT_SOFT).pack(pady=(10, 0))
        ctk.CTkLabel(ph, text="MKV · MP4 · AVI · MOV · WebM · FLV · TS · M4V and more",
                     font=ctk.CTkFont(family="Segoe UI", size=12),
                     text_color=TEXT_DIM).pack(pady=(4, 0))
        ctk.CTkLabel(ph, text="Converted files are saved to the  converted/  folder",
                     font=ctk.CTkFont(family="Segoe UI", size=12),
                     text_color=TEXT_DIM).pack(pady=(2, 0))

    # ── File Management ───────────────────────────────────────────────────────

    def _select_files(self):
        paths = filedialog.askopenfilenames(
            title="Select video files",
            filetypes=[
                ("Video files", INPUT_EXTENSIONS),
                ("All files", "*.*"),
            ],
        )
        if paths:
            self.files.extend(p for p in paths if p not in self.files)
            self._refresh()
            self._on_format_change()

    def _clear_files(self):
        self.files.clear()
        self._file_rows.clear()
        self._refresh()

    def _remove_file(self, path: str):
        if path in self.files:
            self.files.remove(path)
            self._file_rows.pop(path, None)
            self._refresh()
            self._on_format_change()

    def _refresh(self):
        for w in self.file_list.winfo_children():
            w.destroy()
        self._file_rows.clear()

        if not self.files:
            self._show_placeholder()
            self.lbl_count.configure(text="No files selected")
            return

        n = len(self.files)
        self.lbl_count.configure(text=f"{n} file{'s' if n != 1 else ''}")

        for i, path in enumerate(self.files):
            row = FileRow(self.file_list, filepath=path,
                         on_remove=self._remove_file, delay_ms=i * 50)
            row.pack(fill="x", pady=3, padx=4)
            self._file_rows[path] = row

    # ── View Files ────────────────────────────────────────────────────────────

    def _open_output_dir(self):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(OUTPUT_DIR))

    # ── Conversion ────────────────────────────────────────────────────────────

    def _start_conversion(self):
        if self._converting:
            return
        if not self.files:
            messagebox.showwarning("No files", "Please add at least one video file.")
            return
        if not self._ffmpeg_path:
            self._ffmpeg_path = check_ffmpeg()
        if not self._ffmpeg_path:
            self._switch_btn_to_install()
            return

        out_fmt = self._fmt_var.get().lower()
        to_convert = [f for f in self.files
                      if Path(f).suffix.lower().lstrip(".") != out_fmt]
        skipped = len(self.files) - len(to_convert)

        if not to_convert:
            messagebox.showwarning(
                "Nothing to convert",
                f"All selected files are already in {out_fmt.upper()} format.",
            )
            return

        if skipped:
            messagebox.showinfo(
                "Files skipped",
                f"{skipped} file(s) are already in {out_fmt.upper()} and will be skipped.",
            )

        self._converting = True
        self.btn_convert.configure(state="disabled", text="Converting…")
        self.btn_select.configure(state="disabled")
        self.progress.configure(progress_color=ACCENT_TEAL)
        self._lbl_global.configure(text=f"File 0 of {len(to_convert)}")
        threading.Thread(target=self._worker, args=(to_convert, out_fmt), daemon=True).start()

    # ─── ETA helper ───────────────────────────────────────────────────────────

    @staticmethod
    def _fmt_eta(seconds: float) -> str:
        s = int(seconds)
        if s <= 0:
            return ""
        if s < 60:
            return f"~{s}s left"
        m, s = divmod(s, 60)
        return f"~{m}m {s}s left"

    def _update_progress(self, global_ratio: float, file_ratio: float,
                         filename: str, eta_secs: float, file_idx: int, total: int):
        """Called on main thread via after()."""
        self.progress.set(global_ratio)
        self._bar_file.set(file_ratio)
        self._lbl_global.configure(
            text=f"File {file_idx} of {total}",
            text_color=ACCENT_GREEN,
        )
        self._lbl_file_name.configure(text=filename)
        eta = self._fmt_eta(eta_secs)
        self._lbl_eta.configure(text=eta)

    def _clear_file_bar(self):
        self._bar_file.set(1.0)
        self._lbl_file_name.configure(text="")
        self._lbl_eta.configure(text="")

    def _probe_audio_codec(self, ffmpeg_path: str, filepath: str) -> str:
        ffprobe = self._ffprobe_path(ffmpeg_path)
        try:
            r = _run_hidden(
                [ffprobe, "-v", "error",
                 "-select_streams", "a:0",
                 "-show_entries", "stream=codec_name",
                 "-of", "default=noprint_wrappers=1:nokey=1",
                 filepath],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10,
            )
            return r.stdout.decode(errors="replace").strip().lower()
        except Exception:
            return ""

    def _probe_duration(self, ffmpeg_path: str, filepath: str) -> float:
        """Return file duration in seconds via ffprobe (0.0 on error)."""
        ffprobe = self._ffprobe_path(ffmpeg_path)
        try:
            r = _run_hidden(
                [ffprobe, "-v", "error",
                 "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1",
                 filepath],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10,
            )
            return float(r.stdout.decode(errors="replace").strip())
        except Exception:
            return 0.0

    @staticmethod
    def _ffprobe_path(ffmpeg_path: str) -> str:
        if FFPROBE_EXE.exists():
            return str(FFPROBE_EXE)
        p = shutil.which("ffprobe")
        if p:
            return p
        return str(Path(ffmpeg_path).parent / "ffprobe.exe")

    def _worker(self, files: list[str], out_fmt: str):
        total = len(files)
        ok, errs = 0, []
        ffmpeg = self._ffmpeg_path or "ffmpeg"
        profile = CONTAINER_PROFILES.get(out_fmt, CONTAINER_PROFILES["mp4"])
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

        results: list[tuple[str, str | None]] = []

        for i, src in enumerate(files, 1):
            stem = Path(src).stem
            out  = OUTPUT_DIR / f"{stem}.{out_fmt}"
            if out.exists():
                c = 1
                while (OUTPUT_DIR / f"{stem} ({c}).{out_fmt}").exists():
                    c += 1
                out = OUTPUT_DIR / f"{stem} ({c}).{out_fmt}"

            # ── Probe duration + audio codec ──────────────────────────────────
            duration    = self._probe_duration(ffmpeg, src)
            audio_codec = self._probe_audio_codec(ffmpeg, src)
            acodecs_ok  = profile["acodecs_ok"]
            need_transcode = (acodecs_ok != "*") and (audio_codec not in acodecs_ok)
            aargs = profile["afallback"] if (need_transcode and profile["afallback"]) else ["-c:a", "copy"]

            short_name = Path(src).name
            self.after(0, lambda n=short_name, idx=i: (
                self._lbl_global.configure(text=f"File {idx} of {total}"),
                self._lbl_file_name.configure(text=n),
                self._bar_file.set(0),
                self._lbl_eta.configure(text=""),
            ))
            self._set_status(f"Converting {i}/{total}: {short_name}")

            format_flags = ["-movflags", "+faststart"] if out_fmt in ("mp4", "mov", "m4v") else []
            cmd = (
                [ffmpeg, "-y", "-i", src]
                + profile["vargs"]
                + aargs
                + format_flags
                + ["-progress", "pipe:1", "-nostats"]
                + [str(out)]
            )

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=flags,
                )

                # Drain stderr in background to prevent pipe-buffer stall
                err_q: queue.Queue[bytes] = queue.Queue()
                def _drain(p=proc, q=err_q):
                    q.put(p.stderr.read())
                threading.Thread(target=_drain, daemon=True).start()

                # Parse progress from stdout (-progress pipe:1 lines)
                cur_us = 0
                speed  = 1.0

                for raw in proc.stdout:
                    line = raw.decode(errors="replace").strip()
                    if line.startswith("out_time_us="):
                        try:
                            cur_us = int(line.split("=", 1)[1])
                        except ValueError:
                            pass
                    elif line.startswith("speed="):
                        try:
                            speed = float(line.split("=", 1)[1].rstrip("x "))
                        except ValueError:
                            pass
                        # Update UI at each progress block (speed= closes the block)
                        if duration > 0 and cur_us > 0:
                            file_r   = min(cur_us / 1_000_000 / duration, 1.0)
                            global_r = (i - 1 + file_r) / total
                            eta      = max((duration - cur_us / 1_000_000) / max(speed, 0.01), 0)
                            self.after(0, lambda gr=global_r, fr=file_r, e=eta:
                                       self._update_progress(gr, fr, short_name, e, i, total))

                proc.wait()
                stderr_bytes = err_q.get(timeout=5)

                if proc.returncode == 0:
                    ok += 1
                    results.append((src, str(out)))
                    self.after(0, lambda gr=(i / total): (
                        self.progress.set(gr),
                        self._bar_file.set(1.0),
                        self._lbl_eta.configure(text="✓ done"),
                    ))
                else:
                    results.append((src, None))
                    errs.append(
                        f"{short_name}: "
                        f"{stderr_bytes.decode(errors='replace').strip().split(chr(10))[-1]}"
                    )
            except Exception as e:
                results.append((src, None))
                errs.append(f"{Path(src).name}: {e}")

        self.after(0, lambda: self._mark_rows(results))
        self._done(ok, total, errs)

    def _mark_rows(self, results: list[tuple[str, str | None]]):
        for src, out in results:
            row = self._file_rows.get(src)
            if row:
                (row.mark_done(out) if out else row.mark_error())

    def _set_status(self, text: str):
        self.after(0, lambda: self.lbl_status.configure(text=text, text_color=TEXT_WHITE))

    def _done(self, ok: int, total: int, errs: list[str]):
        def _f():
            self._converting = False
            self.btn_convert.configure(state="normal", text="Convert All")
            self.btn_select.configure(state="normal")
            self._lbl_file_name.configure(text="")
            self._lbl_eta.configure(text="")
            self._bar_file.set(0)
            if errs:
                self._lbl_global.configure(text=f"{ok}/{total} converted", text_color=ERROR)
                self.lbl_status.configure(
                    text=f"Done — {ok}/{total} converted, {len(errs)} failed",
                    text_color=ERROR)
                self.progress.configure(progress_color=ERROR)
                messagebox.showwarning("Some conversions failed", "\n".join(errs))
                self.after(4000, self._reset_bars)
            else:
                self._lbl_global.configure(
                    text=f"✓ All {total} file{'s' if total != 1 else ''} converted",
                    text_color=SUCCESS)
                self.lbl_status.configure(
                    text=f"✓  All {total} file{'s' if total != 1 else ''} converted!",
                    text_color=SUCCESS)
                self.progress.configure(progress_color=SUCCESS)
                self.after(4000, self._reset_bars)
        self.after(0, _f)

    def _reset_bars(self):
        self.progress.set(0)
        self.progress.configure(progress_color=ACCENT_TEAL)
        self._bar_file.set(0)
        self._lbl_global.configure(text="", text_color=TEXT_DIM)
        self._lbl_file_name.configure(text="")
        self._lbl_eta.configure(text="")
        self.lbl_status.configure(text="Ready", text_color=TEXT_DIM)


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    ConverterApp().mainloop()
