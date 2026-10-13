import os
import base64

import shutil

# Configuração automática do PATH para encontrar o FFmpeg
def _setup_ffmpeg_path():
    if shutil.which("ffmpeg"):
        return
    candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links"),
        os.path.expandvars(r"%USERPROFILE%\AppData\Local\Microsoft\WinGet\Links"),
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
    ]
    for p in candidates:
        if os.path.exists(os.path.join(p, "ffmpeg.exe")):
            if p not in os.environ["PATH"]:
                os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]
            return

    winget_pkgs_dir = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Microsoft\WinGet\Packages")
    if os.path.exists(winget_pkgs_dir):
        for root, dirs, files in os.walk(winget_pkgs_dir):
            if "ffmpeg.exe" in files and "bin" in root:
                if root not in os.environ["PATH"]:
                    os.environ["PATH"] = root + os.pathsep + os.environ["PATH"]
                return

_setup_ffmpeg_path()

import sys
import logging
from logging.handlers import RotatingFileHandler

# Configuração Central de Logs (Arquivo em AppData e Console seguro)
def setup_logging():
    base = os.environ.get("APPDATA")
    app_dir = os.path.join(base, "Offstream") if base else os.path.join(os.path.expanduser("~"), ".offstream")
    os.makedirs(app_dir, exist_ok=True)
    log_file = os.path.join(app_dir, "offstream.log")

    app_logger = logging.getLogger("offstream")
    if app_logger.handlers:
        return app_logger
    app_logger.setLevel(logging.INFO)

    file_handler = RotatingFileHandler(log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    file_handler.setFormatter(formatter)
    app_logger.addHandler(file_handler)

    # Adiciona console somente se stdout estiver disponível (não-None com pythonw)
    if sys.stdout is not None:
        try:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            app_logger.addHandler(console_handler)
        except Exception:
            pass

    return app_logger

logger = setup_logging()

# Configurações de Segurança e Credenciais do Spotify
_CID_OBF = "ZmVmYzdjZmQxMzllNmI0YjQ0NTQyY2E3ZDVmMzNhMWM="
_SEC_OBF = "OTI5OWRlMGQ0OWFjOTEzOTZiYjQ5NDIyNmY5N2Y5MTE="

def get_spotify_credentials():
    env_id = os.environ.get("SPOTIFY_CLIENT_ID")
    env_sec = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if env_id and env_sec:
        return env_id, env_sec

    try:
        client_id = base64.b64decode(_CID_OBF).decode()[::-1]
        client_secret = base64.b64decode(_SEC_OBF).decode()[::-1]
        return client_id, client_secret
    except Exception as e:
        logger.error(f"Erro ao obter credenciais padrão do Spotify: {e}")
        return "", ""

SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET = get_spotify_credentials()

THEME_VARIABLES = {
    "dark": {
        "bg_darker": "#181825",
        "bg_dark": "#1e1e2e",
        "bg_card": "#252535",
        "border_color": "#2d2d3d",
        "text_main": "#ffffff",
        "text_muted": "#a0a0a0",
        "accent": "#4a90e2",
        "accent_hover": "#357abd",
        "accent_pressed": "#2c639e",
        "button_bg": "#353545",
        "button_hover": "#454555",
        "card_hover": "#1e1e30",
        "progress_bg": "#2d2d3d"
    },
    "light": {
        "bg_darker": "#f0f2f5",
        "bg_dark": "#ffffff",
        "bg_card": "#e4e6eb",
        "border_color": "#ccd0d5",
        "text_main": "#1c1e21",
        "text_muted": "#606770",
        "accent": "#0078d4",
        "accent_hover": "#106ebe",
        "accent_pressed": "#205a9e",
        "button_bg": "#d8dadf",
        "button_hover": "#ccd0d5",
        "card_hover": "#ebedf0",
        "progress_bg": "#ccd0d5"
    }
}

GLOBAL_QSS_TEMPLATE = """
QMainWindow {{
    background-color: {bg_darker};
}}

QWidget#content_area {{
    background-color: {bg_darker};
}}

ModernNavBar {{
    background-color: {bg_dark};
    border-right: 1px solid {border_color};
}}

ModernNavBar QPushButton {{
    text-align: left;
    padding: 15px 20px;
    border: none;
    border-radius: 10px;
    color: {text_muted};
    font-size: 14px;
    background-color: transparent;
    margin: 5px 10px;
}}

ModernNavBar QPushButton:hover {{
    background-color: {button_hover};
    color: {text_main};
}}

ModernNavBar QPushButton:checked {{
    background-color: {button_bg};
    color: {text_main};
    border-left: 3px solid {accent};
}}

ModernNavBar QLabel {{
    color: {text_main};
}}

/* Search bar frame */
QFrame#search_frame {{
    background-color: {bg_card};
    border-radius: 30px;
    border: 1px solid {border_color};
}}

QFrame#search_frame QLineEdit {{
    background: transparent;
    border: none;
    color: {text_main};
    font-size: 16px;
    padding-left: 10px;
}}

QFrame#search_frame QPushButton {{
    background-color: {button_bg};
    border-radius: 15px;
    color: {text_main};
    padding: 8px 15px;
    border: none;
}}

QFrame#search_frame QPushButton:hover {{
    background-color: {button_hover};
}}

/* Grid layout frame and Settings frame */
QFrame#content_grid_frame, QFrame#setting_frame, QFrame#downloads_group {{
    background-color: {bg_dark};
    border-radius: 20px;
    border: 1px solid {border_color};
}}

QFrame#content_grid_frame QLabel, QFrame#setting_frame QLabel, QFrame#downloads_group QLabel {{
    color: {text_main};
    border: none;
    background: transparent;
}}

/* QLineEdit globally (except search frame QLineEdit which is transparent) */
QLineEdit {{
    background-color: {bg_card};
    border: 1px solid {border_color};
    border-radius: 8px;
    color: {text_main};
    padding: 8px;
}}

QLineEdit:read-only {{
    color: {text_muted};
}}

/* Labels */
QLabel {{
    color: {text_main};
}}

QLabel#preview_frame {{
    background-color: {bg_darker};
    border-radius: 15px;
    color: {text_muted};
    font-size: 14px;
}}

/* Manual Cover Panel */
QFrame#manual_cover_panel {{
    background-color: {bg_card};
    border-radius: 12px;
    border: 1px solid {border_color};
}}

/* QComboBox */
QComboBox {{
    background-color: {bg_card};
    border: 1px solid {border_color};
    border-radius: 8px;
    padding: 5px 10px;
    color: {text_main};
    min-width: 100px;
}}

QComboBox::drop-down {{
    border: none;
}}

QComboBox QAbstractItemView {{
    background-color: {bg_card};
    color: {text_main};
    selection-background-color: {accent};
    selection-color: {text_main};
}}

/* Buttons */
QPushButton {{
    border: none;
}}

QPushButton#download_btn {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {accent}, stop:1 {accent_hover});
    border-radius: 22px;
    color: white;
    font-weight: bold;
    font-size: 14px;
    border: 1px solid {accent_hover};
}}

QPushButton#download_btn:hover {{
    background-color: {accent_hover};
}}

QPushButton#download_btn:pressed {{
    margin-top: 2px;
}}

QPushButton#download_btn:disabled {{
    background-color: {button_bg};
    color: {text_muted};
    border: 1px solid {border_color};
}}

/* Secondary Buttons like cancel_btn, dir_btn, etc. */
QPushButton#cancel_btn, QPushButton#clear_btn, QPushButton#dir_btn,
QPushButton#btn_load_manual_cover, QPushButton#btn_download_cover_only, QPushButton#btn_copy_cover_link,
QPushButton#save_settings_btn, QPushButton#choose_dir_settings_btn {{
    background-color: {button_bg};
    border-radius: 20px;
    color: {text_muted};
    border: 1px solid {border_color};
    padding: 0 20px;
}}

QPushButton#cancel_btn:hover, QPushButton#clear_btn:hover, QPushButton#dir_btn:hover,
QPushButton#btn_load_manual_cover:hover, QPushButton#btn_download_cover_only:hover, QPushButton#btn_copy_cover_link:hover,
QPushButton#save_settings_btn:hover, QPushButton#choose_dir_settings_btn:hover {{
    background-color: {button_hover};
    color: {text_main};
}}

QPushButton#dir_btn {{
    border-radius: 8px;
    padding: 0;
}}

QPushButton#btn_load_manual_cover, QPushButton#btn_download_cover_only, QPushButton#btn_copy_cover_link {{
    border-radius: 6px;
    padding: 0 10px;
}}

/* QListWidget styles */
QListWidget {{
    background-color: {bg_dark};
    border-radius: 15px;
    border: 1px solid {border_color};
    padding: 10px;
    color: {text_main};
}}

QListWidget::item {{
    padding: 2px;
    border-bottom: 1px solid {border_color};
}}

QListWidget::item:hover {{
    background-color: {card_hover};
}}

/* Scroll Areas */
QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollArea > QWidget, QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QWidget#downloads_container {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: {bg_darker};
    width: 6px;
    border-radius: 3px;
}}

QScrollBar::handle:vertical {{
    background: {button_bg};
    border-radius: 3px;
    min-height: 20px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

/* QSlider and QSpinBox / QCheckBox in Settings */
QSlider::groove:horizontal {{
    height: 6px;
    background: {progress_bg};
    border-radius: 3px;
}}

QSlider::handle:horizontal {{
    background: {accent};
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}}

QSlider::handle:horizontal:hover {{
    background: {accent_hover};
}}

QCheckBox {{
    color: {text_muted};
    font-size: 13px;
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 2px solid {border_color};
    background: {bg_card};
}}

QCheckBox::indicator:checked {{
    background-color: {accent};
    border: 2px solid {accent};
}}

QCheckBox::indicator:hover {{
    border: 2px solid {accent};
}}

/* DownloadItemWidget and custom cards */
DownloadItemWidget {{
    background-color: {bg_card};
    border-radius: 12px;
    margin-bottom: 10px;
}}

DownloadItemWidget QLabel {{
    color: {text_main};
    background: transparent;
}}

DownloadItemWidget QFrame#progress_bar {{
    background-color: {progress_bg};
    border-radius: 2px;
}}

DownloadItemWidget QFrame#progress_fill {{
    background-color: {accent};
    border-radius: 2px;
}}
"""
