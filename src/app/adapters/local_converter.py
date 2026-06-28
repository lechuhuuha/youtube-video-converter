import subprocess
from pathlib import Path


class FfmpegConverter:
    def convert(self, source_path):
        source_path = Path(source_path)
        if source_path.suffix.lower() != ".mp4":
            raise ValueError("Only .mp4 files are supported")

        mp3_path = source_path.with_suffix(".mp3")
        if mp3_path.exists():
            raise FileExistsError(f"{mp3_path.name} already exists")

        command = [
            _load_ffmpeg_path(),
            "-hide_banner",
            "-nostdin",
            "-n",
            "-i",
            str(source_path),
            "-map",
            "0:a:0",
            "-vn",
            "-codec:a",
            "libmp3lame",
            "-q:a",
            "2",
            str(mp3_path),
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0:
            mp3_path.unlink(missing_ok=True)
            raise RuntimeError(_format_ffmpeg_error(completed))

        return mp3_path


def _load_ffmpeg_path():
    try:
        import imageio_ffmpeg
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "imageio-ffmpeg is not installed. Install it with: pip install imageio-ffmpeg"
        ) from error
    return imageio_ffmpeg.get_ffmpeg_exe()


def _format_ffmpeg_error(completed):
    output = "\n".join(
        line for line in (completed.stderr, completed.stdout) if line.strip()
    ).strip()
    if not output:
        return f"ffmpeg failed with exit code {completed.returncode}"

    lines = output.splitlines()
    tail = "\n".join(lines[-20:])
    return f"ffmpeg failed with exit code {completed.returncode}:\n{tail}"
