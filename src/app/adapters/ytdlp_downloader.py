import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

from ..domain.errors import (
    COOKIE_RETRY_ERROR_TERMS,
    build_download_error,
    build_invalid_cookies_error,
    build_python_too_old_help,
    has_invalid_cookie_warning,
)
from ..utils.logging import write_download_log
from .cookie_store import CookieStore


class YtDlpDownloader:
    name = "yt-dlp"

    def __init__(self, cookie_store=None):
        self.cookie_store = cookie_store or CookieStore()

    def supports(self, url: str) -> bool:
        return urlparse(url).scheme in {"http", "https"}

    def download(self, url, output_dir, output_format):
        if sys.version_info < (3, 10):
            raise RuntimeError(build_python_too_old_help())

        YoutubeDL = _load_youtube_dl()
        write_download_log(f"yt-dlp version: {_get_ytdlp_version()}")
        last_error = None
        cookie_sources = self.cookie_store.cookie_sources()

        for cookie_source in cookie_sources:
            for prefer_hls in _hls_attempts(output_format):
                write_download_log(
                    "yt-dlp attempt: "
                    f"url={url}, format={output_format.value}, "
                    f"cookie_source={cookie_source or 'none'}, prefer_hls={prefer_hls}"
                )
                options = self._build_options(
                    output_dir,
                    output_format,
                    prefer_hls,
                    cookie_source,
                )
                diagnostic_logger = YtDlpDiagnosticLogger()
                options["logger"] = diagnostic_logger

                try:
                    with YoutubeDL(options) as downloader:
                        info = downloader.extract_info(url, download=True)
                except Exception as error:
                    last_error = error
                    write_download_log(f"yt-dlp attempt failed: {error}")
                    if (
                        cookie_source == "file"
                        and has_invalid_cookie_warning(diagnostic_logger.messages)
                    ):
                        raise build_invalid_cookies_error(error)

                    if _should_retry_with_cookie_file(error):
                        if cookie_source == cookie_sources[-1]:
                            raise build_download_error(
                                error,
                                tried_cookie_file=cookie_source == "file",
                            )
                        break
                else:
                    write_download_log(
                        f"yt-dlp attempt succeeded: {info.get('title', 'Online download')}"
                    )
                    return info.get("title", "Online download")

        raise build_download_error(last_error)

    def _build_options(self, output_dir, output_format, prefer_hls, cookie_source=None):
        output_template = str(Path(output_dir) / "%(title).200B [%(id)s].%(ext)s")
        options = {
            "noplaylist": True,
            "outtmpl": output_template,
            "noprogress": True,
            "retries": 3,
            "fragment_retries": 3,
            "skip_unavailable_fragments": False,
            "sleep_interval_requests": 1,
            "sleep_interval": 2,
            "max_sleep_interval": 5,
            "windowsfilenames": True,
        }

        js_runtimes = _get_available_js_runtimes()
        if js_runtimes:
            options["js_runtimes"] = js_runtimes

        if cookie_source == "file":
            options["cookiefile"] = str(self.cookie_store.path)

        try:
            import imageio_ffmpeg
        except ModuleNotFoundError:
            pass
        else:
            options["ffmpeg_location"] = imageio_ffmpeg.get_ffmpeg_exe()

        try:
            import curl_cffi  # noqa: F401
            from yt_dlp.networking.impersonate import ImpersonateTarget
        except ModuleNotFoundError:
            pass
        else:
            options["impersonate"] = ImpersonateTarget.from_str("chrome")

        if output_format == "mp3":
            options.update(
                {
                    "format": _build_audio_format_selector(prefer_hls),
                    "postprocessors": [
                        {
                            "key": "FFmpegExtractAudio",
                            "preferredcodec": "mp3",
                            "preferredquality": "192",
                        }
                    ],
                }
            )
        else:
            options.update(
                {
                    "format": _build_video_format_selector(prefer_hls),
                    "format_sort": ["fps", "res", "br"],
                    "format_sort_force": True,
                    "merge_output_format": "mp4",
                }
            )

        return options


def _load_youtube_dl():
    try:
        from yt_dlp import YoutubeDL
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "yt-dlp is not installed. Install it with: pip install yt-dlp"
        ) from error
    return YoutubeDL


def _get_ytdlp_version():
    try:
        from yt_dlp.version import __version__
    except Exception:
        return "unknown"
    return __version__


class YtDlpDiagnosticLogger:
    def __init__(self):
        self.messages = []

    def debug(self, message):
        write_download_log(f"yt-dlp: {message}")

    def warning(self, message):
        self.messages.append(message)
        write_download_log(f"yt-dlp warning: {message}")

    def error(self, message):
        self.messages.append(message)
        write_download_log(f"yt-dlp error: {message}")


def _build_audio_format_selector(prefer_hls):
    if prefer_hls:
        return "ba[protocol^=m3u8]/b[protocol^=m3u8]"
    return (
        "ba[protocol^=http][protocol!*=dash]/"
        "ba[protocol^=http]/"
        "b[protocol^=http][protocol!*=dash]/"
        "b[protocol^=http]"
    )


def _build_video_format_selector(prefer_hls):
    if prefer_hls:
        return (
            "bv*[fps>=50][ext=mp4][protocol^=m3u8]+ba[ext=m4a][protocol^=m3u8]/"
            "b[fps>=50][ext=mp4][protocol^=m3u8]/"
            "bv*[fps>=50][protocol^=m3u8]+ba[protocol^=m3u8]/"
            "b[fps>=50][protocol^=m3u8]/"
            "bv*[ext=mp4][protocol^=m3u8]+ba[ext=m4a][protocol^=m3u8]/"
            "b[ext=mp4][protocol^=m3u8]/"
            "bv*[protocol^=m3u8]+ba[protocol^=m3u8]/"
            "b[protocol^=m3u8]/best"
        )
    return (
        "bv*[fps>=50][ext=mp4]+ba[ext=m4a]/"
        "b[fps>=50][ext=mp4]/"
        "bv*[fps>=50]+ba/"
        "b[fps>=50]/"
        "bv*[ext=mp4]+ba[ext=m4a]/"
        "b[ext=mp4]/best[ext=mp4]/best"
    )


def _get_available_js_runtimes():
    runtimes = {}
    for runtime in ("deno", "node", "quickjs", "bun"):
        if shutil.which(runtime):
            runtimes[runtime] = {}
    return runtimes


def _hls_attempts(output_format):
    if output_format == "mp3":
        return (False,)
    return True, False


def _should_retry_with_cookie_file(error):
    error_message = str(error).lower()
    return any(term in error_message for term in COOKIE_RETRY_ERROR_TERMS)
