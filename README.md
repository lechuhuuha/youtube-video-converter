# MP4 / MP3 Converter

Download YouTube videos as MP3 or MP4, or convert local MP4 files to MP3.

## Requirements

- Python 3.10 or newer
- Node.js 22.0.0 or newer, or Deno 2.3.0 or newer, recommended so yt-dlp can solve YouTube JavaScript challenges
- Optional: `cookies.txt` for restricted YouTube videos

To create `cookies.txt`:

1. Install the Chrome extension `Get cookies.txt LOCALLY`.
2. Sign in to YouTube in Chrome.
3. Open YouTube, click the extension, and export/copy the cookies.
4. Save the file as `cookies.txt` beside `main.py`.

`cookies.txt` contains browser session data. Keep it private and do not share it.

### Windows Node setup with nvm

If you use nvm-windows, install and select Node.js 22:

```bat
nvm install 22
nvm use 22
node --version
```

`node --version` should print `v22...` or newer. If it still shows `v20...`,
close and reopen the terminal, then run `nvm use 22` again.

## Installation

```bash
# Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate    # Linux / macOS
# .venv\Scripts\activate     # Windows

# Install the package
pip install -e .
```

## Make Commands

If you have `make` installed, these commands are the fastest way to get started.

### First-time setup

```bash
# Normal setup for your current OS
make setup

# Faster YouTube setup with the latest pre-release yt-dlp packages
make setup-fast
```

Use the fast setup when YouTube downloads fail after a site change, or when you
want the newest yt-dlp fixes immediately.

### Run options

```bash
# Current OS
make run

# Windows
make run-windows

# Linux / macOS
make run-linux
```

Useful maintenance commands:

```bash
# Refresh yt-dlp packages only
make update-ytdlp

# Check package dependencies and Python syntax
make check
```

## Usage

### Interactive mode (easiest)

```bash
python main.py
```

Follow the prompts: paste URLs, pick a format, choose a folder.

### Command-line mode

```bash
# Download a single video as MP3
python main.py https://youtube.com/watch?v=xxx --format mp3

# Download from a file of URLs
python main.py -f urls.txt --format mp4 -o ~/videos

# Convert local MP4 files to MP3
python main.py --local video.mp4 *.mp4
```

Run `python main.py --help` for all options.

### GUI mode (Windows / Linux with display)

When no arguments are provided and a display is available, a Tkinter GUI launches automatically.

## Notes

- Put each URL on its own line for bulk downloads
- Duplicate YouTube links with tracking parameters are skipped automatically
- MP4 downloads prefer high-FPS formats when YouTube provides them
- `cookies.txt`, `download.log`, and `error.log` are ignored by Git
- If a YouTube download fails, check the troubleshooting FAQ below

## Troubleshooting FAQ

### Where can I see the real error?

The app writes logs beside `main.py`:

- `download.log` contains yt-dlp download details.
- `error.log` contains the Python traceback for failed jobs.

Both files are ignored by Git.

### YouTube download fails with `HTTP Error 403: Forbidden`

Try these in order:

1. Update yt-dlp in the active virtual environment:

   ```bash
   python -m pip install -U --pre "yt-dlp[default,curl-cffi]" yt-dlp-ejs imageio-ffmpeg
   ```

2. Export a fresh `cookies.txt`.
3. Install Node.js 22.0.0+ or Deno 2.3.0+, then restart the terminal.
4. If the same video still fails, it may need a yt-dlp PO-token provider:
   https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide

### Downloads work, then slow down or start failing

YouTube can throttle or block repeated automated requests. Use smaller batches,
wait before retrying failed URLs, and keep yt-dlp updated.

### The log says `cookies are no longer valid`

Your browser rotated the session cookies. Export a new `cookies.txt` from a
fresh YouTube browser session, replace the old file beside `main.py`, then run
the download again.

### The log says `No supported JavaScript runtime could be found`

Install Node.js 22.0.0+ or Deno 2.3.0+. After installing it, close and reopen
the terminal so the app can find the new command on your `PATH`.

If you already have Node.js but still see this warning, check the version:

```bash
node --version
```

Node.js 20 is too old for the current yt-dlp YouTube challenge solver.

### The log says `Requested format is not available`

Update yt-dlp, refresh `cookies.txt`, and try the other output format. Some
videos expose different formats depending on YouTube, region, login state, and
yt-dlp version.

### The log says `The downloaded file is empty`

This usually means YouTube blocked the selected media stream. Update yt-dlp,
refresh `cookies.txt`, and retry. MP3 downloads are configured to avoid the HLS
format path that commonly causes this error.

### Bulk download stops on one video

The app records the failed URL and continues with the rest of the batch. Check
`download.log` for the failed URL, then retry that one after applying the fix
from the matching FAQ item above.

## License

MIT License - see [LICENSE](LICENSE) for details.
