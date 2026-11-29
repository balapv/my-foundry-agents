"""FFmpeg/ffprobe access: locate the tools, build argument lists, run them, and parse probes.

Every command is an argument list run without a shell, so file names (including ones derived from
manifest segment IDs) are never interpreted by a shell. Paths are made absolute so a file name can
never be mistaken for an option.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Callable, Mapping, Sequence

ENV_FFMPEG = "VOICE_POLISH_FFMPEG"

SETUP_HELP = (
    "FFmpeg (ffmpeg and ffprobe) is required for video assembly and was not found.\n"
    "  Windows: winget install --id Gyan.FFmpeg -e   (then open a new terminal)\n"
    "  macOS:   brew install ffmpeg\n"
    f"Or point {ENV_FFMPEG} (or --ffmpeg) at the ffmpeg executable or the folder containing ffmpeg and ffprobe."
)

PROBE_ENTRIES = (
    "format=duration,start_time,format_name,bit_rate"
    ":stream=index,codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,"
    "time_base,start_time,duration,nb_frames,sample_rate,channels,channel_layout,sample_fmt,bit_rate"
)

Runner = Callable[..., subprocess.CompletedProcess]


class FFmpegError(Exception):
    """An FFmpeg or ffprobe invocation failed."""


class FFmpegNotFoundError(FFmpegError):
    """FFmpeg or ffprobe is not installed or not where it was configured."""


def _exe(name: str) -> str:
    return name + (".exe" if os.name == "nt" else "")


@dataclass(frozen=True)
class FFmpegTools:
    ffmpeg: Path
    ffprobe: Path


def locate_tools(
    explicit: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> FFmpegTools:
    """Find ffmpeg and ffprobe: ``explicit`` / ``VOICE_POLISH_FFMPEG`` (file or folder), else PATH."""
    environ = os.environ if environ is None else environ
    configured = explicit or environ.get(ENV_FFMPEG, "").strip() or None
    if configured:
        path = Path(configured)
        ffmpeg = path / _exe("ffmpeg") if path.is_dir() else path
        ffprobe = ffmpeg.with_name("ffprobe" + ffmpeg.suffix)
        missing = [str(p) for p in (ffmpeg, ffprobe) if not p.is_file()]
        if missing:
            raise FFmpegNotFoundError(f"Not found: {', '.join(missing)}\n{SETUP_HELP}")
        return FFmpegTools(ffmpeg, ffprobe)
    found = {name: which(name) for name in ("ffmpeg", "ffprobe")}
    if not all(found.values()):
        raise FFmpegNotFoundError(SETUP_HELP)
    return FFmpegTools(Path(found["ffmpeg"]), Path(found["ffprobe"]))


def _p(path: str | Path) -> str:
    return str(Path(path).resolve())


_QUIET = ["-nostdin", "-hide_banner", "-loglevel", "error"]


def probe_command(ffprobe: Path, media: Path) -> list[str]:
    return [str(ffprobe), "-v", "error", "-show_entries", PROBE_ENTRIES, "-of", "json", _p(media)]


def decode_audio_command(
    ffmpeg: Path, media: Path, dst: Path, *, sample_rate: int, channels: int
) -> list[str]:
    """Decode the first audio stream to raw interleaved float32 (lossless intermediate).

    ``aresample=async=1:first_pts=0`` keeps the samples aligned to the container timeline: any
    start offset is padded with silence instead of shifting the audio earlier.
    """
    return [
        str(ffmpeg), *_QUIET, "-y", "-i", _p(media),
        "-map", "0:a:0", "-vn", "-sn", "-dn",
        "-af", "aresample=async=1:first_pts=0",
        "-ac", str(channels), "-ar", str(sample_rate),
        "-c:a", "pcm_f32le", "-f", "f32le", _p(dst),
    ]  # fmt: skip


def mux_command(
    ffmpeg: Path, video: Path, audio: Path, dst: Path, *, sample_rate: int, channels: int, audio_bitrate: str
) -> list[str]:
    """Stream-copy the source video and encode the constructed audio track as AAC."""
    return [
        str(ffmpeg), *_QUIET, "-y",
        "-i", _p(video), "-i", _p(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", audio_bitrate, "-ar", str(sample_rate), "-ac", str(channels),
        "-map_metadata", "0", "-movflags", "+faststart",
        "-f", "mp4", _p(dst),
    ]  # fmt: skip


def video_md5_command(ffmpeg: Path, media: Path) -> list[str]:
    """MD5 of the first video stream's packets, without decoding (``MD5=<hex>`` on stdout)."""
    return [str(ffmpeg), *_QUIET, "-i", _p(media), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"]


def video_packets_command(ffprobe: Path, media: Path) -> list[str]:
    return [
        str(ffprobe), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts_time,duration_time", "-of", "csv=p=0", _p(media),
    ]  # fmt: skip


def run(cmd: Sequence[str], *, runner: Runner = subprocess.run, timeout: float | None = 1800) -> str:
    """Run a command (never via a shell) and return stdout; raise ``FFmpegError`` with stderr on failure."""
    tool = Path(cmd[0]).name
    try:
        proc = runner(
            list(cmd), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False
        )
    except FileNotFoundError as exc:
        raise FFmpegNotFoundError(f"{tool} could not be started ({exc}).\n{SETUP_HELP}") from exc
    except subprocess.TimeoutExpired as exc:
        raise FFmpegError(f"{tool} timed out after {timeout}s") from exc
    except OSError as exc:
        raise FFmpegError(f"{tool} could not be started: {exc}") from exc
    if proc.returncode != 0:
        detail = "\n".join((proc.stderr or "").strip().splitlines()[-8:]) or "no error output"
        raise FFmpegError(f"{tool} failed with exit code {proc.returncode}: {detail}")
    return proc.stdout or ""


# --- probe results ------------------------------------------------------------------------------


def _float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _int(value: object) -> int | None:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def frame_rate(value: str | None) -> float | None:
    try:
        rate = Fraction(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return float(rate) if rate > 0 else None


@dataclass(frozen=True)
class VideoInfo:
    codec: str
    profile: str | None
    width: int
    height: int
    pix_fmt: str | None
    r_frame_rate: str | None
    avg_frame_rate: str | None
    start_time: float | None
    duration: float | None
    nb_frames: int | None
    bit_rate: int | None

    @property
    def fps(self) -> float | None:
        return frame_rate(self.avg_frame_rate) or frame_rate(self.r_frame_rate)


@dataclass(frozen=True)
class AudioInfo:
    codec: str
    profile: str | None
    sample_rate: int
    channels: int
    channel_layout: str | None
    sample_fmt: str | None
    start_time: float | None
    duration: float | None
    bit_rate: int | None


@dataclass(frozen=True)
class MediaInfo:
    path: Path
    format_name: str | None
    duration: float | None
    video: VideoInfo | None
    audio: AudioInfo | None

    @property
    def video_duration(self) -> float | None:
        return (self.video.duration if self.video else None) or self.duration


def parse_probe(path: Path, text: str) -> MediaInfo:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise FFmpegError(f"ffprobe returned unreadable output for {path}: {exc}") from exc
    fmt = data.get("format") or {}
    video = audio = None
    for s in data.get("streams") or []:
        if s.get("codec_type") == "video" and video is None and s.get("width"):
            video = VideoInfo(
                codec=s.get("codec_name", "unknown"),
                profile=s.get("profile"),
                width=int(s["width"]),
                height=int(s["height"]),
                pix_fmt=s.get("pix_fmt"),
                r_frame_rate=s.get("r_frame_rate"),
                avg_frame_rate=s.get("avg_frame_rate"),
                start_time=_float(s.get("start_time")),
                duration=_float(s.get("duration")),
                nb_frames=_int(s.get("nb_frames")),
                bit_rate=_int(s.get("bit_rate")),
            )
        elif s.get("codec_type") == "audio" and audio is None:
            audio = AudioInfo(
                codec=s.get("codec_name", "unknown"),
                profile=s.get("profile"),
                sample_rate=_int(s.get("sample_rate")) or 0,
                channels=_int(s.get("channels")) or 0,
                channel_layout=s.get("channel_layout"),
                sample_fmt=s.get("sample_fmt"),
                start_time=_float(s.get("start_time")),
                duration=_float(s.get("duration")),
                bit_rate=_int(s.get("bit_rate")),
            )
    return MediaInfo(path, fmt.get("format_name"), _float(fmt.get("duration")), video, audio)


class FFmpegBackend:
    """The media operations assembly needs, implemented with FFmpeg."""

    def __init__(self, tools: FFmpegTools, runner: Runner = subprocess.run):
        self.tools = tools
        self.runner = runner

    def _run(self, cmd: list[str]) -> str:
        return run(cmd, runner=self.runner)

    def probe(self, media: Path) -> MediaInfo:
        return parse_probe(Path(media), self._run(probe_command(self.tools.ffprobe, media)))

    def decode_audio(self, media: Path, dst: Path, *, sample_rate: int, channels: int) -> Path:
        self._run(decode_audio_command(self.tools.ffmpeg, media, dst, sample_rate=sample_rate, channels=channels))
        return dst

    def mux(self, video: Path, audio: Path, dst: Path, *, sample_rate: int, channels: int, audio_bitrate: str) -> Path:
        self._run(
            mux_command(
                self.tools.ffmpeg, video, audio, dst,
                sample_rate=sample_rate, channels=channels, audio_bitrate=audio_bitrate,
            )
        )  # fmt: skip
        return dst

    def video_md5(self, media: Path) -> str:
        out = self._run(video_md5_command(self.tools.ffmpeg, media)).strip()
        if not out.startswith("MD5="):
            raise FFmpegError(f"Unexpected md5 output for {media}: {out[:80]!r}")
        return out[4:]

    def video_packet_times(self, media: Path) -> list[tuple[float, float]]:
        times = []
        for line in self._run(video_packets_command(self.tools.ffprobe, media)).splitlines():
            parts = line.strip().split(",")
            if len(parts) >= 2 and _float(parts[0]) is not None:
                times.append((float(parts[0]), _float(parts[1]) or 0.0))
        return times


def packet_times_digest(times: list[tuple[float, float]]) -> str:
    """Stable digest of packet timing (microsecond resolution) for the report."""
    digest = hashlib.sha256()
    for pts, dur in times:
        digest.update(f"{round(pts * 1e6)},{round(dur * 1e6)};".encode())
    return digest.hexdigest()
