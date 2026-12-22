import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from ..domain.errors import (
    COOKIE_RETRY_ERROR_TERMS,
    build_download_error,
    build_invalid_cookies_error,
    build_js_runtime_error,
    build_python_too_old_help,
    has_js_runtime_warning,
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
        write_download_log(f"JavaScript runtimes: {_describe_js_runtimes()}")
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

                    if (
                        cookie_source == cookie_sources[-1]
                        and has_js_runtime_warning(diagnostic_logger.messages)
                    ):
                        raise build_js_runtime_error(error, _describe_js_runtimes())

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


JS_RUNTIME_CHECKS = (
    ("deno", "deno", (2, 3, 0), None, "2.3.0+"),
    ("node", "node", (22, 0, 0), None, "22.0.0+"),
    ("quickjs", "qjs", (2023, 12, 9), None, "2023-12-09+"),
    ("bun", "bun", (1, 2, 11), None, "1.2.11+"),
)


def _get_available_js_runtimes():
    runtimes, _statuses = _inspect_js_runtimes()
    return runtimes


def _describe_js_runtimes():
    _runtimes, statuses = _inspect_js_runtimes()
    return "; ".join(statuses)


@lru_cache(maxsize=1)
def _inspect_js_runtimes():
    runtimes = {}
    statuses = []

    for runtime, executable, minimum, maximum, requirement in JS_RUNTIME_CHECKS:
        candidate_paths = _runtime_candidate_paths(runtime, executable)
        if not candidate_paths:
            statuses.append(f"{runtime}: not found")
            continue

        selected_runtime = None
        unsupported_statuses = []

        for path in candidate_paths:
            version_text = _read_runtime_version(path)
            parsed_version = _parse_version_tuple(version_text)
            if parsed_version and not _version_in_range(
                parsed_version, minimum, maximum
            ):
                unsupported_statuses.append(
                    f"{runtime}: {version_text} at {path} "
                    f"(not used; requires {requirement})"
                )
                continue

            selected_runtime = path, version_text
            break

        if selected_runtime:
            path, version_text = selected_runtime
            runtimes[runtime] = {"path": path}
            if version_text:
                statuses.append(f"{runtime}: {version_text} at {path}")
            else:
                statuses.append(f"{runtime}: found at {path}")
        else:
            statuses.extend(unsupported_statuses)

    return runtimes, statuses


def _runtime_candidate_paths(runtime, executable):
    paths = []
    _append_existing_path(paths, shutil.which(executable))

    if runtime == "node":
        for path in _nvm_windows_node_paths():
            _append_existing_path(paths, path)

    return paths


def _append_existing_path(paths, path):
    if not path:
        return

    normalized_path = str(Path(path))
    if normalized_path not in paths and Path(normalized_path).exists():
        paths.append(normalized_path)


def _nvm_windows_node_paths():
    if sys.platform != "win32":
        return []

    paths = []
    for symlink_path in _nvm_windows_symlink_paths():
        _append_existing_path(paths, Path(symlink_path) / "node.exe")

    for nvm_home in _nvm_windows_home_paths():
        for version_dir in _sorted_nvm_version_dirs(nvm_home):
            _append_existing_path(paths, version_dir / "node.exe")

    return paths


def _nvm_windows_home_paths():
    paths = []
    _append_existing_path(paths, os.environ.get("NVM_HOME"))
    _append_existing_path(paths, _read_windows_env_value("NVM_HOME"))
    _append_existing_path(paths, Path.home() / "AppData" / "Local" / "nvm")

    return paths


def _nvm_windows_symlink_paths():
    paths = []
    _append_existing_path(paths, os.environ.get("NVM_SYMLINK"))
    _append_existing_path(paths, _read_windows_env_value("NVM_SYMLINK"))

    for nvm_home in _nvm_windows_home_paths():
        _append_existing_path(paths, _read_nvm_settings_value(nvm_home, "path"))

    return paths


def _sorted_nvm_version_dirs(nvm_home):
    nvm_home = Path(nvm_home)
    if not nvm_home.exists():
        return []

    version_dirs = []
    for path in nvm_home.glob("v*"):
        parsed_version = _parse_version_tuple(path.name)
        if path.is_dir() and parsed_version:
            version_dirs.append((parsed_version, path))

    version_dirs.sort(reverse=True)
    return [path for _version, path in version_dirs]


def _read_nvm_settings_value(nvm_home, key):
    settings_path = Path(nvm_home) / "settings.txt"
    try:
        lines = settings_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None

    prefix = f"{key}:"
    for line in lines:
        if line.lower().startswith(prefix):
            return line.split(":", 1)[1].strip()

    return None


def _read_windows_env_value(name):
    try:
        import winreg
    except ImportError:
        return None

    locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
        ),
    )

    for hive, subkey in locations:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                value, _value_type = winreg.QueryValueEx(key, name)
        except OSError:
            continue
        return os.path.expandvars(value)

    return None


def _read_runtime_version(path):
    try:
        completed = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return ""

    output = "\n".join(
        line for line in (completed.stdout, completed.stderr) if line.strip()
    ).strip()
    return output.splitlines()[0].strip() if output else ""


def _parse_version_tuple(text):
    match = re.search(r"(\d+)(?:[.-](\d+))?(?:[.-](\d+))?", text)
    if not match:
        return None
    return tuple(int(part or 0) for part in match.groups())


def _version_in_range(version, minimum, maximum):
    if version < minimum:
        return False
    if maximum is not None and version > maximum:
        return False
    return True


def _hls_attempts(output_format):
    if output_format == "mp3":
        return (False,)
    return True, False


def _should_retry_with_cookie_file(error):
    error_message = str(error).lower()
    return any(term in error_message for term in COOKIE_RETRY_ERROR_TERMS)
