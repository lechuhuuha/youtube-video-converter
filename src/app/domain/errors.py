import re
import sys


DOWNLOAD_BLOCKED_HELP = (
    "The video site blocked this download with HTTP 403.\n\n"
    "Try these fixes:\n"
    "1. Use Python 3.10 or newer.\n"
    "2. Update yt-dlp in the active virtualenv:\n"
    '   python -m pip install -U --pre "yt-dlp[default,curl-cffi]" '
    "yt-dlp-ejs imageio-ffmpeg\n"
    "3. Export a fresh cookies.txt if the video needs your browser session.\n"
    "4. If it still fails, this video may need a yt-dlp PO-token provider:\n"
    "https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide"
)

COOKIE_FILE_HELP = (
    "The video may require your browser session. Export browser cookies to "
    "cookies.txt and place that file beside main.py, then run again.\n\n"
    "Do not disable Chrome security settings for this. cookies.txt is sensitive, "
    "so keep it private and delete it when you no longer need it."
)

COOKIE_RETRY_ERROR_TERMS = (
    "this video is not available",
    "video unavailable",
    "private video",
    "this video is private",
    "removed by the uploader",
    "has been removed",
    "not available in your country",
    "members-only",
    "sign in to confirm your age",
    "age-restricted",
)


INVALID_COOKIE_WARNING_TERMS = (
    "provided youtube account cookies are no longer valid",
    "cookies are no longer valid",
    "rotated in the browser",
)


JS_RUNTIME_WARNING_TERMS = (
    "no supported javascript runtime",
    "signature solving failed",
    "n challenge solving failed",
    "challenge solver script",
    "only images are available",
)


def get_python_version_text():
    return ".".join(str(part) for part in sys.version_info[:3])


def build_python_too_old_help():
    return (
        "Online downloads need Python 3.10 or newer because yt-dlp no longer "
        "supports Python 3.9.\n\n"
        f"Current Python: {get_python_version_text()}\n"
        f"Current executable: {sys.executable}\n\n"
        "Create or activate your Python 3.10+ venv and reinstall dependencies:\n\n"
        "python3 -m venv .venv\n"
        "source .venv/bin/activate\n"
        "python --version\n"
        "pip install -e .\n"
        "python main.py"
    )


def describe_error(error):
    error_type = type(error).__name__
    error_message = str(error).strip()

    if error_message:
        return f"{error_type}: {error_message}"

    return f"{error_type}: No error message was provided by the library."


def build_download_error(error, tried_cookie_file=False):
    if error is None:
        return RuntimeError("Download failed before yt-dlp returned an error.")

    error_message = str(error)
    error_message_lower = error_message.lower()

    cookie_error_terms = (
        "failed to load cookies",
        "failed to decrypt with dpapi",
        "could not copy chrome cookie database",
    )

    if any(term in error_message_lower for term in cookie_error_terms):
        return RuntimeError(
            "Could not load cookies.txt. Export a fresh cookies.txt file and place "
            "it beside main.py, then run again.\n\n"
            f"Original error:\n{strip_ansi(error_message)}"
        )

    if any(term in error_message_lower for term in COOKIE_RETRY_ERROR_TERMS):
        if tried_cookie_file:
            return RuntimeError(
                "The program tried cookies.txt, but YouTube still did not make "
                "the video available. The video may be private, restricted, or "
                "unavailable to that browser session.\n\n"
                f"Original error:\n{strip_ansi(error_message)}"
            )

        return RuntimeError(
            f"YouTube says this video is unavailable.\n\n{COOKIE_FILE_HELP}\n\n"
            f"Original error:\n{strip_ansi(error_message)}"
        )

    blocked_terms = ("403", "forbidden", "po token", "sabr")

    if any(term in error_message_lower for term in blocked_terms):
        return RuntimeError(
            f"{DOWNLOAD_BLOCKED_HELP}\n\nOriginal error:\n{strip_ansi(error_message)}"
        )

    if "downloaded file is empty" in error_message_lower:
        return RuntimeError(
            "YouTube returned an empty media stream for the selected format. "
            "In the latest log this happened after yt-dlp selected an HLS "
            "format and every fragment was blocked with HTTP 403.\n\n"
            "The app now avoids HLS for MP3 downloads. If this still fails, "
            "update yt-dlp in the active venv and export a fresh cookies.txt.\n\n"
            f"Original error:\n{strip_ansi(error_message)}"
        )

    if "requested format is not available" in error_message_lower:
        return RuntimeError(
            "YouTube did not provide a downloadable audio/video format for the "
            "selected output type. Try exporting a fresh cookies.txt from a new "
            "private/incognito YouTube session. If it still fails, install Node.js "
            "or Deno, update yt-dlp, or try the other output type.\n\n"
            f"Original error:\n{strip_ansi(error_message)}"
        )

    return error


def build_invalid_cookies_error(error):
    return RuntimeError(
        "cookies.txt is present, but YouTube says the account cookies are no "
        "longer valid. They were likely rotated by the browser.\n\n"
        "Export a fresh cookies.txt from a new private/incognito YouTube session, "
        "place it beside main.py, close that private/incognito window, then run "
        "the download again.\n\n"
        f"Original error:\n{strip_ansi(str(error))}"
    )


def build_js_runtime_error(error, runtime_status=None):
    runtime_details = ""
    if runtime_status:
        runtime_details = f"\n\nRuntime check:\n{runtime_status}"

    return RuntimeError(
        "YouTube requires a supported JavaScript runtime for this video, but "
        "yt-dlp could not solve the YouTube signature/challenge.\n\n"
        "Install or update one of these, then close and reopen the terminal:\n"
        "- Node.js 22.0.0 or newer\n"
        "- Deno 2.3.0 or newer\n\n"
        "After that, run the app again with your existing cookies.txt."
        f"{runtime_details}\n\n"
        f"Original error:\n{strip_ansi(str(error))}"
    )


def has_invalid_cookie_warning(messages):
    text = "\n".join(str(message).lower() for message in messages)
    return any(term in text for term in INVALID_COOKIE_WARNING_TERMS)


def has_js_runtime_warning(messages):
    text = "\n".join(str(message).lower() for message in messages)
    return any(term in text for term in JS_RUNTIME_WARNING_TERMS)


def strip_ansi(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)
