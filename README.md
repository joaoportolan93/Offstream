<div align="center">
  <img src="assets/banner_offstream.png" alt="Offstream Pro" width="100%">
  
  # Offstream Pro
  
  **Your Premium Media Downloader for Windows**
  
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
  [![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
  [![PySide6](https://img.shields.io/badge/PySide6-6.10+-green.svg)](https://pypi.org/project/PySide6/)
  [![yt-dlp](https://img.shields.io/badge/yt--dlp-latest-red.svg)](https://github.com/yt-dlp/yt-dlp)
  [![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey.svg)]()

  [🇧🇷 Português](README_PT.md) | [🇺🇸 English](README.md)
  
</div>

---

### 📖 Documentation / Documentação
| [CODE OF CONDUCT](CODE_OF_CONDUCT.md) | [CONTRIBUTING](CONTRIBUTING.md) | [SECURITY](SECURITY.md) |
| :---: | :---: | :---: |
| [CÓDIGO DE CONDUTA](CODE_OF_CONDUCT_PT.md) | [CONTRIBUINDO](CONTRIBUTING_PT.md) | [SEGURANÇA](SECURITY_PT.md) |

---

## 🌟 About the Project

**Offstream Pro** is a modern, high-performance media downloader designed specifically for Windows desktop. Built with **Python** and **PySide6 (Qt6)**, it combines an ultra-refined dark theme with a resilient, multithreaded downloading architecture.

Whether you need 4K/8K YouTube videos, complete Spotify playlists, audio with embedded metadata and 1:1 square artwork, or direct song search without opening a browser, Offstream Pro delivers a seamless, reliable experience.

---

## 🧩 Architecture

```mermaid
graph TD
    subgraph UI ["PySide6 Desktop Interface"]
        NAV[Modern Navigation Bar]
        P_HOME[Home & Preview Page]
        P_HIST[History Page]
        P_FAV[Favorites Page]
        P_SET[Settings Page]
        W_CARD[Real-time Download Cards]
    end

    subgraph Manager ["Download & Concurrency Core"]
        DM[DownloadManager - QObject]
        POOL[ThreadPoolExecutor]
        SIG[Thread-safe Qt Signals]
        CANCEL[Per-Task Cancellation]
    end

    subgraph Engines ["Engine & Extractor Backends"]
        YTDL[yt-dlp + Node.js Solver]
        SPOT[SpotDL + Spotify API]
        FFMPEG[FFmpeg Audio Converter]
        COOKIES[Browser Cookie Resolver]
    end

    subgraph Persistence ["Storage & Native Windows Integration"]
        STORAGE[Atomic Storage - %APPDATA%/Offstream]
        LOGS[Rotating Logger]
        TRAY[QSystemTrayIcon & Notifications]
        LOCK[QLockFile Single Instance]
    end

    UI --> Manager
    Manager --> Engines
    Manager --> Persistence
```

---

## 🚀 Key Features

- 🎨 **Modern Dark UI**: Carefully crafted dark design with smooth transitions, custom widgets, and responsive layout.
- ⚡ **Asynchronous DownloadManager**: Thread pool concurrency with non-blocking Qt signals and cancellation per individual download.
- 📊 **Real-time Download Metrics**: Native progress bar featuring percentage, live transfer rate (`MB/s`), downloaded/total bytes, ETA, and clear status stages (*Downloading*, *Converting*, *Embedding metadata*).
- 🏷️ **Rich Metadata & 1:1 Album Art**: Automatically tags Title, Artist, and Album with embedded square album covers on MP3, Opus, and M4A/AAC files.
- 🎯 **Global Drag & Drop**: Drag links directly from any browser into the application window to inspect and start downloads instantly.
- 🔍 **Integrated YouTube Search**: Search directly by typing song or video names into the input field (`ytsearch5`) with a single-click selection dialog.
- 🛡️ **Anti-Bot & Cookie Integration**: Built-in support for Node.js JS runtime challenges and automatic cookie extraction from browsers (Zen Browser, Chrome, Firefox, Edge, Brave, Opera).
- 🪟 **Native Windows Integration**:
  - Official application icon and Taskbar grouping via `AppUserModelID`.
  - Minimize to system tray (`QSystemTrayIcon`) while downloads are active.
  - Native Windows notifications when downloads complete.
  - Single-instance protection (`QLockFile`) preventing duplicate processes.
  - 1-click **Desktop Shortcut creator** (`Offstream Pro.lnk`) launching without console window (`pythonw.exe` or standalone executable).
- 💾 **Robust Atomic Storage**: Settings, history, and favorites stored safely in `%APPDATA%\Offstream` with atomic writes (`.tmp` → replace) and automatic `.bak` recovery.

---

## 🛠️ Installation & Setup

### Requirements
- **Windows 10 / 11**
- **Python 3.10+**
- **FFmpeg** (automatically detected in WinGet, standard paths, or PATH)
- **Node.js** (recommended for YouTube challenge solving)

### 1. Clone the repository
```bash
git clone https://github.com/joaoportolan93/Offstream.git
cd Offstream
```

### 2. Create and activate a virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the application
```bash
python app.py
```
*(Or launch silently with `pythonw app.py` / use the Desktop Shortcut)*

---

## 📦 Building Standalone Executable (`Offstream.exe`)

You can compile a single standalone `.exe` without console windows using PyInstaller:

```bash
pyinstaller Offstream.spec --noconfirm
```

The resulting executable will be generated at:
```
dist/Offstream.exe
```

---

## 🧪 Testing

Run the automated test suite (`unittest`):

```bash
python -m unittest discover tests
```

---

## 🤝 Contributing

Contributions are welcome! Please check out our [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.