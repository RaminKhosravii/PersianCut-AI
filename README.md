# PersianCut AI

<p align="center">
  <strong>A Persian-first, AI-assisted desktop video editing workspace for gaming content.</strong>
</p>

<p align="center">
  <a href="https://github.com/RaminKhosravii/PersianCut-AI"><img src="https://img.shields.io/badge/status-active%20development-8B5CF6?style=for-the-badge" alt="Active development"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-Desktop%20UI-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/FFmpeg-media%20engine-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="MIT License">
</p>

PersianCut AI is an experimental desktop video-editing project focused on Persian-speaking gaming creators. Its long-term goal is to bring a professional editing workspace and AI-assisted workflows together: media organization, a multi-track timeline, gameplay analysis, Persian subtitles, context-aware meme and sound selection, and controlled rendering.

The application is being developed with **Python, PySide6, and FFmpeg**, with an emphasis on a responsive interface and practical performance on modest Windows PCs.

> **Project status:** Active development — version 0.2.0-development. This repository contains an early desktop UI and media-process foundation. It is not yet a complete nonlinear video editor, and the planned AI editing features should not be considered implemented.

## Features

### Available in the current development snapshot

- **Desktop interface:** PySide6-based multi-panel application with a dark theme and right-to-left layout direction.
- **Media import:** add common video and audio files to the project media panel.
- **Initial timeline layout:** visual lanes for video, memes/overlays, sound effects, subtitles, and music.
- **Project persistence:** save and reopen media references and basic timeline clip positions in a versioned `.pcut` file; legacy 0.2.0 project files are migrated when their media references are unambiguous.
- **Process Center foundation:** task status, elapsed time, progress field, process details, and a live log panel.
- **System monitoring:** display CPU and memory usage when `psutil` is available.
- **FFmpeg integration:** perform a basic media decode check and transcode the first imported source to H.264/AAC in an MKV or MP4 container.

### Not implemented yet

The following are planned capabilities, not completed features:

- Real preview playback and frame-accurate navigation
- Fully editable multi-track timeline (selection, drag, trim, split, snapping, and track controls)
- Automatic scene and silence analysis beyond the current decode-check task
- Gameplay highlight and semantic event detection
- Persian speech recognition and subtitle generation
- Intelligent Iranian meme and sound-effect matching
- Timeline-based compositing, transitions, effects, and audio mixing
- Full project rendering and export validation
- Production Windows installer and bundled dependencies

## Project direction

PersianCut AI is being designed around a creator-focused workflow:

1. **Import media** — organize gameplay footage, audio, images, and meme assets.
2. **Analyze footage** — detect scenes, silence, speech, and potentially engaging gameplay moments.
3. **Build an editable timeline** — arrange source clips, overlays, subtitles, sound effects, and music.
4. **Assist the edit** — suggest Persian subtitles, memes, effects, and sound design while keeping manual control available.
5. **Render and validate** — export the edited sequence and verify the resulting media file.

Only the interface and a limited subset of the media-process foundation are present today. The complete workflow above is the development target.

## Technology stack

| Component | Technology | Purpose |
|---|---|---|
| Desktop UI | PySide6 / Qt | Native desktop interface |
| Media processing | FFmpeg | Decode checks and source transcoding |
| System monitoring | psutil | CPU and memory statistics |
| Project format | JSON-based .pcut | Save basic project state |
| Language | Python 3.11+ | Application and processing logic |

## Requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.11 or newer
- FFmpeg and FFprobe installed and available on PATH
- Python dependencies from requirements.txt
- 8 GB RAM is the current target baseline; performance depends on source resolution, codecs, and storage speed.

The project is being optimized for CPU-based workflows and integrated graphics. Some future AI features may require optional model downloads or additional resources.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/RaminKhosravii/PersianCut-AI.git
cd PersianCut-AI
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can run the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install FFmpeg

Install a Windows FFmpeg build and add its `bin` directory to the system PATH. FFmpeg and FFprobe are external command-line tools; no `ffmpeg-python` package is required. See the Persian setup guide [راهنمای نصب FFmpeg](docs/FFMPEG_SETUP_FA.md). Open a new terminal and verify:

```powershell
ffmpeg -version
```

The application can open without FFmpeg, but media analysis and export actions that depend on it will not work.

### 5. Launch PersianCut AI

```powershell
python main.py
```

## Development and tests

Run the current automated syntax test:

```powershell
python -m unittest discover -s tests -v
```

Compile all Python modules:

```powershell
python -m compileall -q .
```

The automated suite covers domain validation, timeline operations, project serialization and migration, bounded history, the UI/domain bridge, and FFmpeg metadata parsing. It does not establish that full rendering, interactive timeline editing, or Windows packaging are production-ready. Manual Windows testing and broader integration tests are still required.

## Project structure

```text
PersianCut-AI/
├── .github/
│   └── workflows/
│       └── python-checks.yml   # Windows Python syntax checks
├── persiancut/
│   ├── __init__.py
│   ├── main_window.py          # Main PySide6 application window
│   ├── processes.py            # External process runner and task status
│   └── timeline.py             # Initial multi-lane timeline widget
├── tests/
│   └── test_imports.py         # Python syntax validation
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── main.py                     # Application entry point
└── requirements.txt
```

## Privacy and file handling

- Source media files are referenced by path; they are not uploaded to a remote service by the current application.
- Avoid committing personal videos, audio recordings, meme collections, project files, logs, or other private content.
- Keep API keys, credentials, and local configuration out of version control.
- The current project file stores local media paths. Moving a project to another computer may require relinking its source files.
- Future cloud or AI integrations will need clearly documented data-flow and privacy controls before release.

## Roadmap

- [x] Initial PySide6 desktop workspace
- [x] Media import panel
- [x] Initial multi-lane timeline visualization
- [x] Basic .pcut project save
- [x] Process Center table and log panel foundation
- [x] CPU and RAM monitoring
- [x] FFmpeg decode-check and single-source transcode foundation
- [ ] Real media metadata probing and thumbnail generation
- [ ] Preview playback and frame navigation
- [ ] Editable multi-track timeline
- [ ] Robust background task queue and cancellation
- [ ] Accurate per-task progress and structured error reporting
- [ ] Scene, silence, and audio analysis
- [ ] Persian speech recognition and subtitle editing
- [ ] Context-aware meme and sound-effect suggestions
- [ ] Timeline compositing, transitions, and audio mixing
- [ ] Full-sequence rendering and output validation
- [ ] Windows packaging and installer
- [ ] Expanded unit, integration, and Windows UI tests

## Contributing

Issues, bug reports, and focused pull requests are welcome.

Before opening an issue, include:

1. Windows edition and build
2. Python version and architecture
3. FFmpeg version
4. Steps to reproduce the problem
5. Relevant application logs or traceback

For code contributions, keep changes focused, document behavior, and test the affected functionality. See CONTRIBUTING.md.

## License

This project is licensed under the MIT License. See LICENSE for details.

---

<p align="center">
  Built with Python, PySide6, and FFmpeg.
</p>
