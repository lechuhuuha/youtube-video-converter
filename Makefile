.PHONY: help setup setup-fast run check \
	setup-linux setup-fast-linux run-linux check-linux \
	setup-windows setup-fast-windows run-windows check-windows \
	update-ytdlp update-ytdlp-linux update-ytdlp-windows

VENV ?= .venv
LINUX_PYTHON ?= python3
WINDOWS_PYTHON ?= py -3
YTDLP_FAST_DEPS = --pre "yt-dlp[default,curl-cffi]" yt-dlp-ejs imageio-ffmpeg

ifeq ($(OS),Windows_NT)
PYTHON_BOOTSTRAP ?= $(WINDOWS_PYTHON)
VENV_PYTHON ?= $(VENV)/Scripts/python.exe
else
PYTHON_BOOTSTRAP ?= $(LINUX_PYTHON)
VENV_PYTHON ?= $(VENV)/bin/python
endif

help:
	@echo "Setup targets:"
	@echo "  make setup              Create .venv and install the app for this OS"
	@echo "  make setup-fast         Setup plus latest pre-release yt-dlp packages"
	@echo "  make update-ytdlp       Refresh yt-dlp packages in the current .venv"
	@echo ""
	@echo "Run targets:"
	@echo "  make run                Run the app for this OS"
	@echo "  make check              Run dependency and syntax checks for this OS"
	@echo ""
	@echo "Explicit OS targets:"
	@echo "  make setup-linux        make setup-fast-linux        make run-linux"
	@echo "  make setup-windows      make setup-fast-windows      make run-windows"

setup:
	$(PYTHON_BOOTSTRAP) -m venv $(VENV)
	$(VENV_PYTHON) -m pip install -U pip
	$(VENV_PYTHON) -m pip install -e .

setup-fast: setup update-ytdlp

update-ytdlp:
	$(VENV_PYTHON) -m pip install -U $(YTDLP_FAST_DEPS)

run:
	$(VENV_PYTHON) main.py

check:
	$(VENV_PYTHON) -m pip check
	$(VENV_PYTHON) -m compileall -q main.py src

setup-linux:
	$(LINUX_PYTHON) -m venv $(VENV)
	$(VENV)/bin/python -m pip install -U pip
	$(VENV)/bin/python -m pip install -e .

setup-fast-linux: setup-linux update-ytdlp-linux

update-ytdlp-linux:
	$(VENV)/bin/python -m pip install -U $(YTDLP_FAST_DEPS)

run-linux:
	$(VENV)/bin/python main.py

check-linux:
	$(VENV)/bin/python -m pip check
	$(VENV)/bin/python -m compileall -q main.py src

setup-windows:
	$(WINDOWS_PYTHON) -m venv $(VENV)
	$(VENV)/Scripts/python.exe -m pip install -U pip
	$(VENV)/Scripts/python.exe -m pip install -e .

setup-fast-windows: setup-windows update-ytdlp-windows

update-ytdlp-windows:
	$(VENV)/Scripts/python.exe -m pip install -U $(YTDLP_FAST_DEPS)

run-windows:
	$(VENV)/Scripts/python.exe main.py

check-windows:
	$(VENV)/Scripts/python.exe -m pip check
	$(VENV)/Scripts/python.exe -m compileall -q main.py src
