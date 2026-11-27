# PersianCut AI Pro

PersianCut AI is an open-source, Windows-focused Persian video-editing workspace in active development. The goal is a professional multi-panel editing interface combined with AI-assisted gaming-video workflows.

> Current release: 0.2.0-development. This is an early UI and process-management foundation, not a finished nonlinear editor. Preview playback, editable multi-track timeline operations, semantic gameplay analysis, Persian ASR, smart meme matching, and composited multi-layer rendering are not implemented yet.

## Current foundation
- PySide6 desktop workspace with a dark, RTL-oriented interface
- Media import panel and project save (.pcut)
- Initial visual timeline with video, meme, SFX, subtitle, and music lanes
- Process Center table and live log panel
- CPU/RAM status display through psutil
- FFmpeg-based media decode check and single-source transcode export
- Basic Python syntax test

## Planned direction
1. Real media probing, thumbnails, and preview playback
2. Selectable, draggable, trim-capable multi-track timeline
3. Reliable task queue, cancellation, progress reporting, and error inspection
4. Audio analysis, scene/silence detection, and Persian speech recognition
5. Context-aware Iranian meme/SFX matching with manual override
6. Multi-layer rendering, subtitle styling, audio mixing, and export validation
7. Windows packaging, installer, and automated test coverage

## Requirements
- Windows 10/11, 64-bit
- Python 3.11+
- FFmpeg available on PATH
- 8 GB RAM is the current minimum target; performance depends on codecs, resolution, and disk speed.

## Run from source (PowerShell)
    py -m venv .venv
    .\\.venv\\Scripts\\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    python main.py

Run syntax tests:
    python -m unittest discover -s tests -v

## Export notes
The current export action transcodes the first imported source file. It does not yet render the timeline or composite overlays. MKV and MP4 containers are offered by the UI; H.264/AAC encoding requires a compatible FFmpeg build.

## Status and contributions
This repository is an early development snapshot. Report reproducible bugs with Windows version, Python version, FFmpeg version, steps, and logs. See CONTRIBUTING.md.

## License
MIT. See LICENSE.
