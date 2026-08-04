import sys
import os
import re
import threading
import queue
import concurrent.futures
import time
import base64
import urllib.request
import json
import platform
import subprocess
from datetime import datetime

# Configuração automática do PATH para encontrar o FFmpeg do WinGet
winget_pkgs_dir = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Microsoft\WinGet\Packages")
if os.path.exists(winget_pkgs_dir):
    for root, dirs, files in os.walk(winget_pkgs_dir):
        if "ffmpeg.exe" in files and "bin" in root:
            if root not in os.environ["PATH"]:
                os.environ["PATH"] = root + os.pathsep + os.environ["PATH"]
            break


from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QFrame, QStackedWidget, QListWidget, QListWidgetItem,
                               QAbstractItemView, QComboBox, QSlider, QScrollArea,
                               QGraphicsDropShadowEffect, QSizePolicy, QFileDialog,
                               QDialog, QCheckBox, QDialogButtonBox, QProgressBar)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QPropertyAnimation, QEasingCurve, QThread
from PySide6.QtGui import QIcon, QFont, QColor, QPixmap, QImage, QPainter, QPainterPath

from yt_dlp import YoutubeDL


def _fetch_image_bytes(url: str, timeout: int = 12) -> bytes:
    """Baixa bytes de uma URL de imagem usando headers de navegador.
    Necessário para CDNs como o YouTube que bloqueiam requisições sem User-Agent."""
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/125.0.0.0 Safari/537.36'
            ),
            'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
            'Referer': 'https://www.youtube.com/',
        }
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


# Configurações de Segurança (Ofuscação Simples)
_CID_OBF = "ZmVmYzdjZmQxMzllNmI0YjQ0NTQyY2E3ZDVmMzNhMWM="
_SEC_OBF = "OTI5OWRlMGQ0OWFjOTEzOTZiYjQ5NDIyNmY5N2Y5MTE="

def get_spotify_credentials():
    try:
        client_id = base64.b64decode(_CID_OBF).decode()[::-1]
        client_secret = base64.b64decode(_SEC_OBF).decode()[::-1]
        return client_id, client_secret
    except:
        return "", ""

SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET = get_spotify_credentials()

# Custom Logger for yt-dlp
class MyLogger:
    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        if "unavailable" in msg.lower() or "not available" in msg.lower():
            print(f"\\n[Offstream] ⚠️ VIDEO INDISPONÍVEL.")
            print("[Offstream] Pulando para o próximo da fila...\\n")
        else:
            print(f"Error: {msg}")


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
        "accent_pressed": "#005a9e",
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


# ===========================================================================
# TrackSelectorDialog - Dialog para seleção de faixas de álbuns e playlists
# ===========================================================================
class TrackSelectorDialog(QDialog):
    update_cover_signal = Signal(QImage)

    def __init__(self, title, tracks, thumbnail_url=None, parent=None):
        """
        tracks: lista de dicts com {'title': str, 'url': str (opcional), 'artist': str (opcional), 'duration': str (opcional)}
        """
        super().__init__(parent)
        self.update_cover_signal.connect(self._apply_cover_from_image)
        self.setWindowTitle("Selecionar Faixas")
        self.setMinimumSize(600, 680)
        self.setMaximumSize(700, 800)
        self.setModal(True)
        self.tracks = tracks
        self.thumbnail_url = thumbnail_url
        self.selected_tracks = []
        self.download_all = False
        self.save_cover = False
        self._setup_ui(title, thumbnail_url)

    def _setup_ui(self, title, thumbnail_url):
        self.setStyleSheet("""
            QDialog {
                background-color: #181825;
                border-radius: 16px;
            }
            QLabel {
                color: white;
            }
            QCheckBox {
                color: #c0c0d0;
                font-size: 13px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 5px;
                border: 2px solid #454555;
                background: #252535;
            }
            QCheckBox::indicator:checked {
                background-color: #4a90e2;
                border: 2px solid #4a90e2;
                image: none;
            }
            QCheckBox::indicator:hover {
                border: 2px solid #4a90e2;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                background: #252535;
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #454565;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Header ---
        header = QFrame()
        header.setStyleSheet("background-color: #1e1e2e; border-bottom: 1px solid #2d2d3d;")
        header.setFixedHeight(180)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 20, 24, 20)
        header_layout.setSpacing(20)

        # Capa do álbum
        self.cover_label = QLabel()
        self.cover_label.setFixedSize(120, 120)
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setStyleSheet("""
            background-color: #252535;
            border-radius: 12px;
            color: #505060;
            font-size: 11px;
        """)
        self.cover_label.setText("Carregando\ncapa...")
        header_layout.addWidget(self.cover_label)

        # Info lado direito do header
        info_layout = QVBoxLayout()
        info_layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 17px; font-weight: bold; color: white;")
        title_label.setWordWrap(True)
        info_layout.addWidget(title_label)

        count_label = QLabel(f"{len(self.tracks)} faixa{'s' if len(self.tracks) != 1 else ''}")
        count_label.setStyleSheet("color: #707080; font-size: 13px;")
        info_layout.addWidget(count_label)

        info_layout.addStretch()

        # Checkbox salvar capa
        self.cover_check = QCheckBox("💾  Salvar imagem de capa na pasta de download")
        self.cover_check.setStyleSheet("""
            QCheckBox { color: #a0a0b0; font-size: 12px; spacing: 8px; }
            QCheckBox::indicator {
                width: 16px; height: 16px;
                border-radius: 4px;
                border: 2px solid #454555;
                background: #252535;
            }
            QCheckBox::indicator:checked { background-color: #4a90e2; border: 2px solid #4a90e2; }
        """)
        info_layout.addWidget(self.cover_check)
        header_layout.addLayout(info_layout)
        root_layout.addWidget(header)

        # --- Controles da lista ---
        controls_bar = QFrame()
        controls_bar.setFixedHeight(48)
        controls_bar.setStyleSheet("background-color: #1a1a2a; border-bottom: 1px solid #252535;")
        controls_layout = QHBoxLayout(controls_bar)
        controls_layout.setContentsMargins(20, 0, 20, 0)

        sel_label = QLabel("Faixas")
        sel_label.setStyleSheet("color: #808090; font-size: 12px; font-weight: bold; letter-spacing: 1px;")
        controls_layout.addWidget(sel_label)
        controls_layout.addStretch()

        sel_all_btn = QPushButton("Selecionar Tudo")
        sel_all_btn.setStyleSheet("""
            QPushButton {
                background: transparent; border: none;
                color: #4a90e2; font-size: 12px;
                padding: 4px 8px; border-radius: 4px;
            }
            QPushButton:hover { background: #252540; }
        """)
        sel_all_btn.clicked.connect(self._select_all)
        controls_layout.addWidget(sel_all_btn)

        desel_all_btn = QPushButton("Desmarcar Tudo")
        desel_all_btn.setStyleSheet("""
            QPushButton {
                background: transparent; border: none;
                color: #808090; font-size: 12px;
                padding: 4px 8px; border-radius: 4px;
            }
            QPushButton:hover { background: #252540; }
        """)
        desel_all_btn.clicked.connect(self._deselect_all)
        controls_layout.addWidget(desel_all_btn)
        root_layout.addWidget(controls_bar)

        # --- Lista de faixas com scroll ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: #181825;")

        tracks_widget = QWidget()
        tracks_widget.setStyleSheet("background: #181825;")
        self.tracks_layout = QVBoxLayout(tracks_widget)
        self.tracks_layout.setContentsMargins(16, 8, 16, 8)
        self.tracks_layout.setSpacing(2)

        self.checkboxes = []
        for i, track in enumerate(self.tracks):
            row = QFrame()
            row.setFixedHeight(52)
            row.setStyleSheet("""
                QFrame {
                    background-color: transparent;
                    border-radius: 8px;
                    border-bottom: 1px solid #232333;
                }
                QFrame:hover { background-color: #1e1e30; }
            """)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 0, 12, 0)
            row_layout.setSpacing(12)

            # Número da faixa
            num_label = QLabel(str(i + 1))
            num_label.setFixedWidth(28)
            num_label.setStyleSheet("color: #505060; font-size: 12px; background: transparent;")
            num_label.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(num_label)

            # Checkbox com o título
            track_title = track.get('title', f'Faixa {i+1}')
            artist = track.get('artist', '')
            display_text = f"{track_title}" + (f" — {artist}" if artist else "")
            cb = QCheckBox(display_text)
            cb.setChecked(True)
            cb.setStyleSheet("""
                QCheckBox { color: #d0d0e0; font-size: 13px; }
                QCheckBox::indicator {
                    width: 17px; height: 17px;
                    border-radius: 4px;
                    border: 2px solid #454555;
                    background: #252535;
                }
                QCheckBox::indicator:checked { background-color: #4a90e2; border: 2px solid #4a90e2; }
            """)
            row_layout.addWidget(cb, 1)

            # Duração (se disponível)
            duration = track.get('duration', '')
            if duration:
                dur_label = QLabel(duration)
                dur_label.setStyleSheet("color: #505060; font-size: 12px; background: transparent;")
                dur_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                row_layout.addWidget(dur_label)

            self.checkboxes.append((cb, track))
            self.tracks_layout.addWidget(row)

        self.tracks_layout.addStretch()
        scroll.setWidget(tracks_widget)
        root_layout.addWidget(scroll, 1)

        # --- Footer com botões de ação ---
        footer = QFrame()
        footer.setFixedHeight(72)
        footer.setStyleSheet("background-color: #1e1e2e; border-top: 1px solid #2d2d3d;")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 12, 20, 12)
        footer_layout.setSpacing(12)

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setFixedHeight(44)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #252535;
                border-radius: 10px;
                color: #a0a0b0;
                border: 1px solid #353545;
                padding: 0 20px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #353545; color: white; }
        """)
        cancel_btn.clicked.connect(self.reject)
        footer_layout.addWidget(cancel_btn)

        footer_layout.addStretch()

        sel_btn = QPushButton("⬇️  Baixar Selecionadas")
        sel_btn.setFixedHeight(44)
        sel_btn.setStyleSheet("""
            QPushButton {
                background-color: #252540;
                border-radius: 10px;
                color: #4a90e2;
                border: 1px solid #4a90e2;
                padding: 0 20px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #303055; }
        """)
        sel_btn.clicked.connect(self._on_download_selected)
        footer_layout.addWidget(sel_btn)

        all_btn = QPushButton("⬇️  Baixar Completo")
        all_btn.setFixedHeight(44)
        all_btn.setStyleSheet("""
            QPushButton {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4a90e2, stop:1 #357abd);
                border-radius: 10px;
                color: white;
                border: none;
                padding: 0 20px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #357abd; }
        """)
        all_btn.clicked.connect(self._on_download_all)
        footer_layout.addWidget(all_btn)

        root_layout.addWidget(footer)

        # Carregar thumbnail em thread separada
        if thumbnail_url:
            threading.Thread(target=self._load_cover, args=(thumbnail_url,), daemon=True).start()

    def _load_cover(self, url):
        try:
            data = _fetch_image_bytes(url)
            image = QImage()
            image.loadFromData(data)
            if image.isNull():
                print(f"[TrackSelector] Imagem nula para: {url}")
                return
            # Passa QImage para a main thread via sinal
            self.update_cover_signal.emit(image)
        except Exception as e:
            print(f"[TrackSelector] Erro ao carregar capa: {e}")

    def _apply_cover_from_image(self, image):
        """Executa na main thread: converte QImage -> QPixmap com cantos arredondados."""
        try:
            pixmap = QPixmap.fromImage(image)
            scaled = pixmap.scaled(120, 120, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if scaled.width() > 120 or scaled.height() > 120:
                x = (scaled.width() - 120) // 2
                y = (scaled.height() - 120) // 2
                scaled = scaled.copy(x, y, 120, 120)

            rounded = QPixmap(QSize(120, 120))
            rounded.fill(Qt.transparent)
            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 120, 120, 12, 12)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, scaled)
            painter.end()

            self._apply_cover(rounded)
        except Exception as e:
            print(f"[TrackSelector] Erro ao renderizar capa: {e}")

    def _apply_cover(self, pixmap):
        """Aplica a thumbnail na label de capa do dialog."""
        self.cover_label.setPixmap(pixmap)
        self.cover_label.setText("")

    def _select_all(self):
        for cb, _ in self.checkboxes:
            cb.setChecked(True)

    def _deselect_all(self):
        for cb, _ in self.checkboxes:
            cb.setChecked(False)

    def _on_download_all(self):
        self.download_all = True
        self.save_cover = self.cover_check.isChecked()
        self.selected_tracks = [track for _, track in self.checkboxes]
        self.accept()

    def _on_download_selected(self):
        self.download_all = False
        self.save_cover = self.cover_check.isChecked()
        self.selected_tracks = [track for cb, track in self.checkboxes if cb.isChecked()]
        if not self.selected_tracks:
            return  # Não faz nada se nada estiver marcado
        self.accept()



class ModernNavBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(250)
        self.setStyleSheet("""
            QFrame {
                background-color: #1e1e2e;
                border-right: 1px solid #2d2d3d;
            }
            QPushButton {
                text-align: left;
                padding: 15px 20px;
                border: none;
                border-radius: 10px;
                color: #a0a0a0;
                font-size: 14px;
                background-color: transparent;
                margin: 5px 10px;
            }
            QPushButton:hover {
                background-color: #2d2d3d;
                color: white;
            }
            QPushButton:checked {
                background-color: linear-gradient(90deg, #2d2d3d 0%, #1e1e2e 100%);
                color: white;
                border-left: 3px solid #4a90e2;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(5)
        layout.setContentsMargins(0, 20, 0, 20)
        
        # Logo Area
        logo_label = QLabel("Offstream")
        logo_label.setStyleSheet("color: white; font-size: 20px; font-weight: bold; padding-left: 20px;")
        layout.addWidget(logo_label)
        
        pro_label = QLabel("Pro")
        pro_label.setStyleSheet("color: #4a90e2; font-size: 12px; font-weight: bold; padding-left: 20px; margin-bottom: 20px;")
        layout.addWidget(pro_label)

        # Buttons
        self.btn_home = self.create_nav_button("🏠 Início")
        self.btn_history = self.create_nav_button("🕒 Histórico")
        self.btn_favorites = self.create_nav_button("⭐ Favoritos")
        self.btn_settings = self.create_nav_button("⚙️ Configurações")

        layout.addWidget(self.btn_home)
        layout.addWidget(self.btn_history)
        layout.addWidget(self.btn_favorites)
        layout.addWidget(self.btn_settings)
        
        layout.addStretch()

    def create_nav_button(self, text):
        btn = QPushButton(text)
        btn.setCheckable(True)
        return btn

def open_file_folder(file_path):
    if not file_path:
        return
    # Use parent directory of the file
    dir_path = os.path.dirname(file_path) if os.path.isfile(file_path) or '.' in os.path.basename(file_path) else file_path
    if not os.path.exists(dir_path):
        return
    try:
        sys_name = platform.system()
        if sys_name == "Windows":
            os.startfile(dir_path)
        elif sys_name == "Darwin":
            subprocess.run(["open", dir_path])
        else:
            subprocess.run(["xdg-open", dir_path])
    except Exception as e:
        print(f"[Offstream] Erro ao abrir pasta: {e}")


class HistoryItemRow(QWidget):
    add_to_favorites_signal = Signal(dict)
    open_folder_signal = Signal(str)

    def __init__(self, entry, parent=None):
        super().__init__(parent)
        self.entry = entry
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 8, 15, 8)
        layout.setSpacing(15)

        # Icon based on source
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(36, 36)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #252535; border-radius: 18px; font-size: 16px;")
        
        source = self.entry.get("fonte", "YouTube")
        if source == "Spotify":
            icon_lbl.setText("🎵")
        else:
            icon_lbl.setText("▶️")
        layout.addWidget(icon_lbl)

        # Metadata
        info_layout = QVBoxLayout()
        info_layout.setSpacing(3)
        
        title_lbl = QLabel(self.entry.get("titulo", "Sem título"))
        title_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: white;")
        title_lbl.setWordWrap(True)
        info_layout.addWidget(title_lbl)

        fmt = self.entry.get("formato", "")
        qual = self.entry.get("qualidade", "")
        qual_str = f" ({qual})" if qual else ""
        date_str = self.entry.get("data_hora", "")
        meta = f"{source} | {fmt}{qual_str} | {date_str}"
        
        meta_lbl = QLabel(meta)
        meta_lbl.setStyleSheet("color: #a0a0a0; font-size: 11px;")
        info_layout.addWidget(meta_lbl)
        
        layout.addLayout(info_layout, 1)

        # Action Buttons
        self.btn_folder = QPushButton("📂")
        self.btn_folder.setFixedSize(32, 32)
        self.btn_folder.setToolTip("Abrir pasta do arquivo")
        self.btn_folder.setCursor(Qt.PointingHandCursor)
        self.btn_folder.setStyleSheet("""
            QPushButton { background-color: #353545; border-radius: 6px; font-size: 14px; }
            QPushButton:hover { background-color: #454555; }
        """)
        self.btn_folder.clicked.connect(lambda: self.open_folder_signal.emit(self.entry.get("caminho", "")))
        layout.addWidget(self.btn_folder)

        self.btn_fav = QPushButton("⭐")
        self.btn_fav.setFixedSize(32, 32)
        self.btn_fav.setToolTip("Adicionar aos Favoritos")
        self.btn_fav.setCursor(Qt.PointingHandCursor)
        self.btn_fav.setStyleSheet("""
            QPushButton { background-color: #353545; border-radius: 6px; font-size: 14px; }
            QPushButton:hover { background-color: #454555; }
        """)
        self.btn_fav.clicked.connect(self.add_to_favorites)
        layout.addWidget(self.btn_fav)

    def add_to_favorites(self):
        data = {
            "titulo": self.entry.get("titulo", "Sem título"),
            "url": self.entry.get("url", ""),
            "thumbnail": self.entry.get("thumbnail_url", ""),
            "formato_preferido": f"{self.entry.get('formato', '')} - {self.entry.get('qualidade', '')}"
        }
        self.add_to_favorites_signal.emit(data)


class FavoriteItemRow(QWidget):
    redownload_signal = Signal(str)
    remove_signal = Signal(dict)

    def __init__(self, entry, parent=None):
        super().__init__(parent)
        self.entry = entry
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 8, 15, 8)
        layout.setSpacing(15)

        # Cover Thumbnail Label
        self.thumb_lbl = QLabel()
        self.thumb_lbl.setFixedSize(50, 50)
        self.thumb_lbl.setAlignment(Qt.AlignCenter)
        self.thumb_lbl.setStyleSheet("background-color: #252535; border-radius: 8px; color: #707080; font-size: 20px;")
        
        # Load Cover Thumbnail if available
        thumb_url = self.entry.get("thumbnail", "")
        if thumb_url:
            self.thumb_lbl.setText("🖼️") # temporary placeholder until loaded
            threading.Thread(target=self._load_thumb, args=(thumb_url,), daemon=True).start()
        else:
            self.thumb_lbl.setText("⭐")
        layout.addWidget(self.thumb_lbl)

        # Info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(3)
        
        title_lbl = QLabel(self.entry.get("titulo", "Sem título"))
        title_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: white;")
        title_lbl.setWordWrap(True)
        info_layout.addWidget(title_lbl)

        meta = f"Adicionado em: {self.entry.get('data_adicao', '')} | Preferência: {self.entry.get('formato_preferido', '')}"
        meta_lbl = QLabel(meta)
        meta_lbl.setStyleSheet("color: #a0a0a0; font-size: 11px;")
        info_layout.addWidget(meta_lbl)
        
        layout.addLayout(info_layout, 1)

        # Action Buttons
        self.btn_dl = QPushButton("⬇️")
        self.btn_dl.setFixedSize(32, 32)
        self.btn_dl.setToolTip("Baixar Novamente")
        self.btn_dl.setCursor(Qt.PointingHandCursor)
        self.btn_dl.setStyleSheet("""
            QPushButton { background-color: #353545; border-radius: 6px; font-size: 14px; }
            QPushButton:hover { background-color: #454555; }
        """)
        self.btn_dl.clicked.connect(lambda: self.redownload_signal.emit(self.entry.get("url", "")))
        layout.addWidget(self.btn_dl)

        self.btn_remove = QPushButton("🗑️")
        self.btn_remove.setFixedSize(32, 32)
        self.btn_remove.setToolTip("Remover dos Favoritos")
        self.btn_remove.setCursor(Qt.PointingHandCursor)
        self.btn_remove.setStyleSheet("""
            QPushButton { background-color: #353545; border-radius: 6px; font-size: 14px; }
            QPushButton:hover { background-color: #e05f5f; color: white; }
        """)
        self.btn_remove.clicked.connect(lambda: self.remove_signal.emit(self.entry))
        layout.addWidget(self.btn_remove)

    def _load_thumb(self, url):
        try:
            data = _fetch_image_bytes(url)
            image = QImage()
            image.loadFromData(data)
            if not image.isNull():
                QTimer.singleShot(0, lambda: self._apply_thumb(image))
        except Exception as e:
            print(f"[FavoriteItemRow] Erro de thumbnail: {e}")

    def _apply_thumb(self, image):
        try:
            pixmap = QPixmap.fromImage(image)
            scaled = pixmap.scaled(50, 50, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            
            # crop to center 50x50
            if scaled.width() > 50 or scaled.height() > 50:
                x = (scaled.width() - 50) // 2
                y = (scaled.height() - 50) // 2
                scaled = scaled.copy(x, y, 50, 50)
                
            rounded = QPixmap(50, 50)
            rounded.fill(Qt.transparent)
            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 50, 50, 8, 8)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, scaled)
            painter.end()
            self.thumb_lbl.setPixmap(rounded)
            self.thumb_lbl.setText("")
        except Exception as e:
            print(f"[FavoriteItemRow] Erro ao renderizar thumbnail: {e}")


class DownloadItemWidget(QFrame):
    add_to_favorites_signal = Signal(dict)

    def __init__(self, title, progress=0, status="Baixando...", parent=None):
        super().__init__(parent)
        self.title = title
        self.url = ""
        self.thumbnail_url = ""
        self.format_pref = ""
        
        self.setMinimumHeight(80)
        self.setObjectName("DownloadItemWidget")
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # Icon
        icon_label = QLabel("▶️")
        icon_label.setFixedSize(40, 40)
        icon_label.setStyleSheet("background-color: #2d2d3d; border-radius: 20px; font-size: 20px; qproperty-alignment: AlignCenter;")
        layout.addWidget(icon_label)
        
        # Info
        info_layout = QVBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.title_lbl.setWordWrap(True)
        
        self.status_lbl = QLabel(status) # Percentage or Status
        self.status_lbl.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        
        info_layout.addWidget(self.title_lbl)
        info_layout.addWidget(self.status_lbl)
        layout.addLayout(info_layout, 1)
        
        # Progress Bar
        self.progress_bar = QFrame()
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setObjectName("progress_bar")
        self.progress_fill = QFrame(self.progress_bar)
        self.progress_fill.setFixedHeight(4)
        self.progress_fill.setObjectName("progress_fill")
        self.set_progress(progress)
        info_layout.addWidget(self.progress_bar)

        # Favorite Star Button
        self.fav_btn = QPushButton("⭐")
        self.fav_btn.setFixedSize(30, 30)
        self.fav_btn.setCursor(Qt.PointingHandCursor)
        self.fav_btn.setToolTip("Adicionar aos Favoritos")
        self.fav_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                font-size: 16px;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
                border-radius: 15px;
            }
        """)
        self.fav_btn.clicked.connect(self.add_to_favorites)
        layout.addWidget(self.fav_btn)

    def add_to_favorites(self):
        data = {
            "titulo": self.title_lbl.text(),
            "url": self.url,
            "thumbnail": self.thumbnail_url,
            "formato_preferido": self.format_pref
        }
        self.add_to_favorites_signal.emit(data)

    def set_progress(self, value):
        width = self.width() if self.width() > 0 else 400 # Approximation
        fill_width = int(width * (value / 100))
        self.progress_fill.setFixedWidth(fill_width)
        if value < 100:
            self.status_lbl.setText(f"{value}%")
        else:
            self.status_lbl.setText("Concluído")


class MediaDownloaderPro(QMainWindow):
    update_video_info_signal = Signal(dict)
    update_spotify_info_signal = Signal(dict)
    update_thumbnail_signal = Signal(QImage)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Offstream Pro")
        self.setMinimumSize(1100, 700)
        
        # Locks
        self.history_lock = threading.Lock()
        self.favorites_lock = threading.Lock()
        self.settings_lock = threading.Lock()
        
        # Logic Variables (Initialize these first!)
        self.download_queue = queue.Queue()
        self.active_downloads = []
        self.download_pool = None
        self.is_spotify_url = False
        self.spotify_songs = None
        self.download_directory = os.path.join(os.path.expanduser("~"), "Downloads")
        self.is_cancelled = False
        
        # Load persistent configurations
        self._load_settings()
        
        # Main Layout
        self.main_widget = QWidget()
        self.setCentralWidget(self.main_widget)
        self.main_layout = QHBoxLayout(self.main_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        # Sidebar
        self.navbar = ModernNavBar()
        self.main_layout.addWidget(self.navbar)
        
        # Content Area
        self.content_area = QStackedWidget()
        self.content_area.setObjectName("content_area")
        self.main_layout.addWidget(self.content_area)
        
        self.setup_home_page()
        self.setup_history_page()
        self.setup_favorites_page()
        self.setup_settings_page()
        
        self.setup_connections()
        
        # Apply Loaded Settings to UI Controls
        self.settings_dir_input.setText(self.download_directory)
        self.dir_input.setText(self.download_directory)
        self.settings_concurrent_slider.setValue(self.concurrent_downloads)
        # Load history and favorites
        self._load_history()
        self._load_favorites()
        
        # Apply theme on startup
        self.apply_theme("dark")

    def setup_home_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        # Search Bar Area
        search_frame = QFrame()
        search_frame.setObjectName("search_frame")
        search_frame.setFixedHeight(60)
        search_layout = QHBoxLayout(search_frame)
        search_layout.setContentsMargins(10, 5, 10, 5)
        
        self.url_input = QLineEdit()
        self.url_input.setObjectName("url_input")
        self.url_input.setPlaceholderText("Cole ou Arraste o URL da Mídia")
        self.url_input.returnPressed.connect(self.check_url)
        
        verify_btn = QPushButton("Verificar Link")
        verify_btn.setObjectName("verify_btn")
        verify_btn.setCursor(Qt.PointingHandCursor)
        verify_btn.clicked.connect(self.check_url)

        search_layout.addWidget(self.url_input)
        search_layout.addWidget(verify_btn)
        
        layout.addWidget(search_frame)
        
        # Main Content Grid (Preview + Controls)
        content_grid_frame = QFrame()
        content_grid_frame.setObjectName("content_grid_frame")
        grid_layout = QHBoxLayout(content_grid_frame)
        grid_layout.setContentsMargins(20, 20, 20, 20)
        grid_layout.setSpacing(30)
        
        # Left side: Preview Box and Manual Cover Controls
        left_layout = QVBoxLayout()
        left_layout.setSpacing(12)
        
        self.preview_frame = QLabel("Preview")
        self.preview_frame.setObjectName("preview_frame")
        self.preview_frame.setAlignment(Qt.AlignCenter)
        self.preview_frame.setFixedSize(320, 180)
        left_layout.addWidget(self.preview_frame)
        
        # Manual Cover Panel
        self.manual_cover_panel = QFrame()
        self.manual_cover_panel.setObjectName("manual_cover_panel")
        manual_cover_layout = QVBoxLayout(self.manual_cover_panel)
        manual_cover_layout.setContentsMargins(10, 10, 10, 10)
        manual_cover_layout.setSpacing(8)
        
        cover_lbl = QLabel("Imagem da Capa (Manual/URL)")
        manual_cover_layout.addWidget(cover_lbl)
        
        self.cover_url_input = QLineEdit()
        self.cover_url_input.setObjectName("cover_url_input")
        self.cover_url_input.setPlaceholderText("Cole o link direto da imagem...")
        manual_cover_layout.addWidget(self.cover_url_input)
        
        cover_actions_layout = QHBoxLayout()
        cover_actions_layout.setSpacing(6)
        
        self.btn_load_manual_cover = QPushButton("🖼️ Carregar")
        self.btn_load_manual_cover.setObjectName("btn_load_manual_cover")
        self.btn_load_manual_cover.setFixedHeight(28)
        self.btn_load_manual_cover.setCursor(Qt.PointingHandCursor)
        self.btn_load_manual_cover.clicked.connect(self.load_manual_cover)
        
        self.btn_download_cover_only = QPushButton("💾 Baixar Capa")
        self.btn_download_cover_only.setObjectName("btn_download_cover_only")
        self.btn_download_cover_only.setFixedHeight(28)
        self.btn_download_cover_only.setCursor(Qt.PointingHandCursor)
        self.btn_download_cover_only.clicked.connect(self.download_cover_only)
        
        self.btn_copy_cover_link = QPushButton("📋 Copiar Link")
        self.btn_copy_cover_link.setObjectName("btn_copy_cover_link")
        self.btn_copy_cover_link.setFixedHeight(28)
        self.btn_copy_cover_link.setCursor(Qt.PointingHandCursor)
        self.btn_copy_cover_link.clicked.connect(self.copy_cover_link)
        
        cover_actions_layout.addWidget(self.btn_load_manual_cover)
        cover_actions_layout.addWidget(self.btn_download_cover_only)
        cover_actions_layout.addWidget(self.btn_copy_cover_link)
        manual_cover_layout.addLayout(cover_actions_layout)
        
        left_layout.addWidget(self.manual_cover_panel)
        self.manual_cover_panel.setVisible(False)
        grid_layout.addLayout(left_layout)
        
        # Right: Controls
        controls_layout = QVBoxLayout()
        controls_layout.setSpacing(15)
        
        # Format & Quality Row
        fq_layout = QHBoxLayout()
        
        self.format_combo = QComboBox()
        self.format_combo.setObjectName("format_combo")
        self.format_combo.addItems(["MP4", "WEBM", "Opus (Melhor)", "AAC 256k", "MP3", "WAV"])
        
        self.quality_combo = QComboBox()
        self.quality_combo.setObjectName("quality_combo")
        self.format_combo.currentTextChanged.connect(self.on_format_changed)
        self.on_format_changed(self.format_combo.currentText())
 
        fq_lbl = QLabel("Formato")
        fq_lbl.setStyleSheet("color: #a0a0a0;")
        fq_layout.addWidget(fq_lbl)
        fq_layout.addWidget(self.format_combo)
        fq_layout.addWidget(QLabel("Qualidade"))
        fq_layout.addWidget(self.quality_combo)
        controls_layout.addLayout(fq_layout)
        
        # Directory
        dir_layout = QHBoxLayout()
        self.dir_input = QLineEdit(self.download_directory)
        self.dir_input.setObjectName("dir_input")
        self.dir_input.setReadOnly(True)
        dir_btn = QPushButton("📂")
        dir_btn.setObjectName("dir_btn")
        dir_btn.setFixedSize(35, 35)
        dir_btn.clicked.connect(self.choose_directory)
        dir_layout.addWidget(self.dir_input)
        dir_layout.addWidget(dir_btn)
        controls_layout.addWidget(QLabel("Diretório de Download"))
        controls_layout.addLayout(dir_layout)
        
        # Action Buttons
        action_layout = QHBoxLayout()
        action_layout.setAlignment(Qt.AlignCenter)
        action_layout.setSpacing(20)
        
        self.download_btn = QPushButton("⬇️ Download")
        self.download_btn.setObjectName("download_btn")
        self.download_btn.setFixedHeight(45)
        self.download_btn.setFixedWidth(140)
        self.download_btn.setEnabled(False) # Default to false until verified
        self.download_btn.clicked.connect(self.start_download)
 
        self.cancel_btn = QPushButton("⏹️ Cancelar")
        self.cancel_btn.setObjectName("cancel_btn")
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_download)
        
        action_layout.addWidget(self.download_btn)
        action_layout.addWidget(self.cancel_btn)
        
        controls_layout.addStretch()
        controls_layout.addLayout(action_layout)
        
        grid_layout.addLayout(controls_layout)
        layout.addWidget(content_grid_frame)
        
        # Active Downloads Section
        downloads_group = QFrame()
        downloads_group.setObjectName("downloads_group")
        dl_layout = QVBoxLayout(downloads_group)
        dl_layout.addWidget(QLabel("Downloads Ativos", styleSheet="font-weight: bold; font-size: 16px; color: white;"))
        
        self.downloads_scroll_area = QScrollArea()
        self.downloads_scroll_area.setObjectName("downloads_scroll_area")
        self.downloads_scroll_area.setWidgetResizable(True)
        self.downloads_container = QWidget()
        self.downloads_container.setObjectName("downloads_container")
        self.downloads_container_layout = QVBoxLayout(self.downloads_container)
        self.downloads_container_layout.setAlignment(Qt.AlignTop)
        self.downloads_scroll_area.setWidget(self.downloads_container)
        
        dl_layout.addWidget(self.downloads_scroll_area)
        
        layout.addWidget(downloads_group)
        
        self.content_area.addWidget(page)

    def setup_history_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        
        title = QLabel("Histórico de Downloads")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: white; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.history_list = QListWidget()
        self.history_list.setObjectName("history_list")
        layout.addWidget(self.history_list)
        
        self.clear_btn = QPushButton("Limpar Histórico")
        self.clear_btn.setObjectName("clear_btn")
        self.clear_btn.setFixedSize(150, 40)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.clear_btn, alignment=Qt.AlignRight)
        
        self.content_area.addWidget(page)

    def setup_favorites_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        
        title = QLabel("Favoritos")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: white; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.favorites_list = QListWidget()
        self.favorites_list.setObjectName("favorites_list")
        layout.addWidget(self.favorites_list)
        
        self.content_area.addWidget(page)

    def setup_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        title = QLabel("Configurações")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: white; margin-bottom: 20px;")
        layout.addWidget(title)
        
        setting_frame = QFrame()
        setting_frame.setObjectName("setting_frame")
        s_layout = QVBoxLayout(setting_frame)
        s_layout.setContentsMargins(25, 25, 25, 25)
        s_layout.setSpacing(20)
        
        s_layout.addWidget(QLabel("Gerais", styleSheet="font-weight: bold; font-size: 18px; color: white;"))
        
        # Download Directory row
        dir_label = QLabel("Diretório de Download:")
        dir_layout = QHBoxLayout()
        self.settings_dir_input = QLineEdit()
        self.settings_dir_input.setReadOnly(True)
        self.settings_dir_btn = QPushButton("Escolher")
        self.settings_dir_btn.setObjectName("choose_dir_settings_btn")
        self.settings_dir_btn.setCursor(Qt.PointingHandCursor)
        self.settings_dir_btn.clicked.connect(self.choose_settings_directory)
        dir_layout.addWidget(self.settings_dir_input)
        dir_layout.addWidget(self.settings_dir_btn)
        
        s_layout.addWidget(dir_label)
        s_layout.addLayout(dir_layout)
        
        # Concurrent Downloads row
        concurrent_label = QLabel("Downloads Simultâneos (1-5):")
        concurrent_layout = QHBoxLayout()
        self.settings_concurrent_slider = QSlider(Qt.Horizontal)
        self.settings_concurrent_slider.setMinimum(1)
        self.settings_concurrent_slider.setMaximum(5)
        self.settings_concurrent_slider.setTickPosition(QSlider.TicksBelow)
        self.settings_concurrent_slider.setTickInterval(1)
        
        self.settings_concurrent_val_lbl = QLabel("1")
        self.settings_concurrent_val_lbl.setFixedWidth(20)
        self.settings_concurrent_slider.valueChanged.connect(
            lambda val: self.settings_concurrent_val_lbl.setText(str(val))
        )
        
        concurrent_layout.addWidget(self.settings_concurrent_slider)
        concurrent_layout.addWidget(self.settings_concurrent_val_lbl)
        
        s_layout.addWidget(concurrent_label)
        s_layout.addLayout(concurrent_layout)
        
        # Save Button
        self.settings_save_btn = QPushButton("Salvar Configurações")
        self.settings_save_btn.setObjectName("save_settings_btn")
        self.settings_save_btn.setFixedHeight(40)
        self.settings_save_btn.setCursor(Qt.PointingHandCursor)
        self.settings_save_btn.clicked.connect(self.save_settings_from_ui)
        s_layout.addWidget(self.settings_save_btn)
        
        layout.addWidget(setting_frame)
        layout.addStretch()
        
        self.content_area.addWidget(page)



    def get_combo_style(self):
        return """
            QComboBox {
                background-color: #252535;
                border: 1px solid #353545;
                border-radius: 8px;
                padding: 5px 10px;
                color: white;
                min-width: 100px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #252535;
                color: white;
                selection-background-color: #4a90e2;
            }
        """

    def get_secondary_btn_style(self):
        return """
            QPushButton {
                background-color: #353545;
                border-radius: 20px;
                color: #a0a0a0;
                border: 1px solid #454555;
                padding: 0 20px;
            }
            QPushButton:hover {
                background-color: #454555;
                color: white;
            }
             QPushButton:disabled {
                opacity: 0.5;
                background-color: #2a2a35;
             }
        """

    def setup_connections(self):
        # Navbar connections
        self.navbar.btn_home.clicked.connect(lambda: self.switch_tab(0))
        self.navbar.btn_history.clicked.connect(lambda: self.switch_tab(1))
        self.navbar.btn_favorites.clicked.connect(lambda: self.switch_tab(2))
        self.navbar.btn_settings.clicked.connect(lambda: self.switch_tab(3))
        # Logic connections
        self.update_video_info_signal.connect(self.update_video_info_ui)
        self.update_spotify_info_signal.connect(self.update_spotify_info_ui)
        self.update_thumbnail_signal.connect(self._apply_thumbnail_from_image)
        
        # Clear history connection
        self.clear_btn.clicked.connect(self.clear_history)

    def switch_tab(self, index):
        self.content_area.setCurrentIndex(index)
        
        # Reset all buttons
        buttons = [self.navbar.btn_home, self.navbar.btn_history, self.navbar.btn_favorites, self.navbar.btn_settings]
        for i, btn in enumerate(buttons):
            btn.setChecked(i == index)
            
        if index == 1:
            self._load_history()
        elif index == 2:
            self._load_favorites()

    def toggle_theme(self):
        new_theme = "light" if getattr(self, "current_theme", "dark") == "dark" else "dark"
        self.apply_theme(new_theme)
        self._save_settings()

    def apply_theme(self, theme_name):
        self.current_theme = theme_name
        self.dark_theme = (theme_name == "dark")
        
        # update setting frame theme checkbox to match
        if hasattr(self, "settings_theme_checkbox"):
            self.settings_theme_checkbox.setChecked(self.dark_theme)
            
        colors = THEME_VARIABLES[theme_name]
        compiled_qss = GLOBAL_QSS_TEMPLATE.format(**colors)
        self.setStyleSheet(compiled_qss)

    def _load_settings(self):
        default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        defaults = {
            "download_directory": default_dir,
            "dark_theme": True,
            "concurrent_downloads": 1
        }
        
        if not os.path.exists("settings.json"):
            self.download_directory = default_dir
            self.dark_theme = True
            self.concurrent_downloads = 1
            self._save_settings()
            return
            
        with self.settings_lock:
            try:
                with open("settings.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                print(f"[Offstream] Configurações corrompidas ou ilegíveis: {e}. Resetando para padrão.")
                data = defaults
                
        self.download_directory = data.get("download_directory", default_dir)
        self.dark_theme = data.get("dark_theme", True)
        self.concurrent_downloads = data.get("concurrent_downloads", 1)

    def _save_settings(self):
        data = {
            "download_directory": self.download_directory,
            "dark_theme": self.dark_theme,
            "concurrent_downloads": self.concurrent_downloads
        }
        with self.settings_lock:
            try:
                with open("settings.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
            except Exception as e:
                print(f"[Offstream] Erro ao salvar configurações: {e}")

    def _load_history(self):
        # Read from json safely
        if not os.path.exists("historico.json"):
            history_data = []
        else:
            with self.history_lock:
                try:
                    with open("historico.json", "r", encoding="utf-8") as f:
                        history_data = json.load(f)
                except Exception as e:
                    print(f"[Offstream] Histórico corrompido: {e}. Zerando histórico.")
                    history_data = []
                    
        # Populate history_list
        self.history_list.clear()
        
        # Load newest first
        for entry in reversed(history_data):
            item = QListWidgetItem(self.history_list)
            row_widget = HistoryItemRow(entry)
            row_widget.add_to_favorites_signal.connect(self._save_favorite)
            row_widget.open_folder_signal.connect(open_file_folder)
            
            item.setSizeHint(row_widget.sizeHint())
            self.history_list.addItem(item)
            self.history_list.setItemWidget(item, row_widget)

    def _save_history_entry(self, title, formato, qualidade, file_path, thumbnail_url, url, source, status="Concluído"):
        entry = {
            "titulo": title,
            "formato": formato,
            "qualidade": qualidade,
            "caminho": file_path,
            "data_hora": datetime.now().strftime("%d/%b/%Y %H:%M:%S"),
            "thumbnail_url": thumbnail_url,
            "fonte": source,
            "url": url,
            "data": datetime.now().strftime("%d/%m/%Y %H:%M"), # backwards compatibility
            "status": status
        }
        
        with self.history_lock:
            history_data = []
            if os.path.exists("historico.json"):
                try:
                    with open("historico.json", "r", encoding="utf-8") as f:
                        history_data = json.load(f)
                except Exception as e:
                    print(f"[Offstream] Erro ao ler histórico: {e}. Sobrescrevendo.")
                    
            history_data.append(entry)
            
            try:
                with open("historico.json", "w", encoding="utf-8") as f:
                    json.dump(history_data, f, indent=4)
            except Exception as e:
                print(f"[Offstream] Erro ao salvar histórico: {e}")
                
        # Trigger reload of history page UI in main thread safely
        QTimer.singleShot(0, lambda: self._load_history())

    def clear_history(self):
        with self.history_lock:
            try:
                with open("historico.json", "w", encoding="utf-8") as f:
                    json.dump([], f, indent=4)
            except Exception as e:
                print(f"[Offstream] Erro ao limpar histórico: {e}")
        self._load_history()

    def _load_favorites(self):
        # Read from json safely
        if not os.path.exists("favoritos.json"):
            favorites_data = []
        else:
            with self.favorites_lock:
                try:
                    with open("favoritos.json", "r", encoding="utf-8") as f:
                        favorites_data = json.load(f)
                except Exception as e:
                    print(f"[Offstream] Favoritos corrompidos: {e}. Zerando favoritos.")
                    favorites_data = []
                    
        # Populate favorites_list
        self.favorites_list.clear()
        
        for entry in reversed(favorites_data):
            item = QListWidgetItem(self.favorites_list)
            row_widget = FavoriteItemRow(entry)
            row_widget.redownload_signal.connect(self.quick_redownload)
            row_widget.remove_signal.connect(self._remove_favorite)
            
            item.setSizeHint(row_widget.sizeHint())
            self.favorites_list.addItem(item)
            self.favorites_list.setItemWidget(item, row_widget)

    def _save_favorite(self, data):
        # data contains: {titulo, url, thumbnail, formato_preferido}
        with self.favorites_lock:
            favorites_data = []
            if os.path.exists("favoritos.json"):
                try:
                    with open("favoritos.json", "r", encoding="utf-8") as f:
                        favorites_data = json.load(f)
                except Exception as e:
                    print(f"[Offstream] Erro ao ler favoritos: {e}")
            
            # Check if url already favorited
            if any(f.get("url") == data.get("url") for f in favorites_data):
                print(f"[Offstream] Item já está nos favoritos: {data.get('titulo')}")
                return
                
            entry = {
                "titulo": data.get("titulo"),
                "url": data.get("url"),
                "thumbnail": data.get("thumbnail"),
                "data_adicao": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "formato_preferido": data.get("formato_preferido")
            }
            favorites_data.append(entry)
            
            try:
                with open("favoritos.json", "w", encoding="utf-8") as f:
                    json.dump(favorites_data, f, indent=4)
            except Exception as e:
                print(f"[Offstream] Erro ao salvar favorito: {e}")
                
        self._load_favorites()

    def _remove_favorite(self, data):
        with self.favorites_lock:
            favorites_data = []
            if os.path.exists("favoritos.json"):
                try:
                    with open("favoritos.json", "r", encoding="utf-8") as f:
                        favorites_data = json.load(f)
                except Exception as e:
                    print(f"[Offstream] Erro ao ler favoritos: {e}")
            
            # Filter out match by url
            favorites_data = [f for f in favorites_data if f.get("url") != data.get("url")]
            
            try:
                with open("favoritos.json", "w", encoding="utf-8") as f:
                    json.dump(favorites_data, f, indent=4)
            except Exception as e:
                print(f"[Offstream] Erro ao salvar favoritos após remoção: {e}")
                
        self._load_favorites()

    def quick_redownload(self, url):
        self.url_input.setText(url)
        self.switch_tab(0) # Switch to Home page
        self.check_url()

    def choose_settings_directory(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Escolher Diretório", self.download_directory)
        if dir_path:
            self.settings_dir_input.setText(dir_path)

    def save_settings_from_ui(self):
        self.download_directory = self.settings_dir_input.text()
        self.dir_input.setText(self.download_directory)
        self.concurrent_downloads = self.settings_concurrent_slider.value()
        self.dark_theme = True
        self.apply_theme("dark")
        self._save_settings()
        
        if self.download_pool is not None:
            self.download_pool.shutdown(wait=False)
            self.download_pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.concurrent_downloads)

    def paste_from_clipboard(self):
        clipboard = QApplication.clipboard()
        self.url_input.setText(clipboard.text())
        self.check_url()

    def check_url(self):
        url = self.url_input.text()
        if not url: return

        # Feedback visual imediato
        self.download_btn.setEnabled(False)
        self.preview_frame.setText("Verificando...")
        self.preview_frame.setPixmap(QPixmap())  # limpa thumb anterior
        self.manual_cover_panel.setVisible(False)

        if "spotify.com" in url:
            self.is_spotify_url = True
            threading.Thread(target=self._fetch_spotify_info, args=(url,), daemon=True).start()
        else:
            self.is_spotify_url = False
            threading.Thread(target=self._fetch_video_info, args=(url,), daemon=True).start()

    def _fetch_video_info(self, url):
        try:
            # Primeira passagem: extrai metadados da playlist/vídeo sem baixar
            ydl_opts = {
                'extract_flat': True,
                'ignoreerrors': True,
                'quiet': True,
                'no_warnings': True,
            }
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return

                entries = [e for e in (info.get('entries') or []) if e]

                # Garante URLs válidas para cada entry
                for entry in entries:
                    raw_url = entry.get('url') or entry.get('webpage_url') or ''
                    vid_id = entry.get('id') or ''
                    if not raw_url.startswith('http') and vid_id:
                        entry['url'] = f'https://www.youtube.com/watch?v={vid_id}'
                    elif raw_url and not raw_url.startswith('http'):
                        # raw_url pode ser o próprio ID
                        entry['url'] = f'https://www.youtube.com/watch?v={raw_url}'

                # --- Resolve thumbnail confiável ---
                # extract_flat retorna URLs de thumb que costumam dar 404.
                # A URL padrão do ytimg.com construída pelo ID é sempre válida.
                thumb_url = ''

                # Tenta primeiro a thumb da playlist inteira (se houver)
                playlist_id = info.get('id', '')
                if playlist_id and info.get('_type') in ('playlist', 'multi_video', None):
                    # Thumbnail do primeiro vídeo da playlist — sempre acessível
                    if entries:
                        first_id = entries[0].get('id', '')
                        if first_id:
                            thumb_url = f'https://i.ytimg.com/vi/{first_id}/hqdefault.jpg'

                # Para vídeo único
                if not thumb_url:
                    vid_id = info.get('id', '')
                    if vid_id:
                        thumb_url = f'https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg'

                # Fallback: URL bruta que o yt-dlp forneceu
                if not thumb_url:
                    thumb_url = info.get('thumbnail', '')
                    if not thumb_url and info.get('thumbnails'):
                        best = max(
                            info['thumbnails'],
                            key=lambda t: (t.get('width', 0) or 0) * (t.get('height', 0) or 0),
                            default=None
                        )
                        thumb_url = best.get('url', '') if best else ''

                print(f"[Thumb] URL resolvida: {thumb_url}")
                info['thumbnail'] = thumb_url
                self.update_video_info_signal.emit(info)

        except Exception as e:
            print(f"Error fetching video info: {e}")


    def _fetch_spotify_info(self, url):
        try:
            from spotdl import Spotdl
            from spotdl.utils.config import DEFAULT_CONFIG
            
            spotdl = Spotdl(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET, downloader_settings=DEFAULT_CONFIG)
            songs = spotdl.search([url])
            
            if not songs: return

            # Basic info gathering similar to previous version
            info = {
                'title': songs[0].name if len(songs) == 1 else (songs[0].list_name or 'Playlist'),
                'thumbnail': songs[0].cover_url,
                'songs': songs
            }
            self.update_spotify_info_signal.emit(info)
        except Exception as e:
            print(f"Error fetching spotify info: {e}")

    def update_video_info_ui(self, info):
        # Armazena info do YouTube/yt-dlp para uso no download
        self.youtube_info = info
        title = info.get('title', '')
        thumbnail_url = info.get('thumbnail')
        n_entries = len([e for e in (info.get('entries') or []) if e is not None])

        if n_entries > 1:
            self.preview_frame.setText(f"🎵 {title}\n{n_entries} faixas")
            self.manual_cover_panel.setVisible(True)
        else:
            self.preview_frame.setText(title[:40] if title else "")
            self.manual_cover_panel.setVisible(False)

        if thumbnail_url:
            self.cover_url_input.setText(thumbnail_url)
            threading.Thread(target=self._load_thumbnail_bg, args=(thumbnail_url,), daemon=True).start()

        print(f"Video Found: {title} ({n_entries} entries)")
        self.download_btn.setEnabled(True)

    def update_spotify_info_ui(self, info):
        self.spotify_songs = info.get('songs')
        self.spotify_album_title = info.get('title', 'Spotify')
        self.spotify_thumbnail_url = info.get('thumbnail', '')
        n_songs = len(self.spotify_songs) if self.spotify_songs else 0
        if n_songs > 1:
            self.preview_frame.setText(f"🎵 {self.spotify_album_title}\n{n_songs} faixas")
        self.manual_cover_panel.setVisible(True)
        if info.get('thumbnail'):
            self.cover_url_input.setText(info['thumbnail'])
            threading.Thread(target=self._load_thumbnail_bg, args=(info['thumbnail'],), daemon=True).start()
        print(f"Spotify Found: {info.get('title')}")
        self.download_btn.setEnabled(True)

    def _load_thumbnail_bg(self, url):
        """Carrega thumbnail em thread de fundo. Só usa QImage (thread-safe)."""
        try:
            data = _fetch_image_bytes(url)
            image = QImage()
            image.loadFromData(data)
            if image.isNull():
                print(f"[Thumb] Imagem nula para: {url}")
                return
            # Passa QImage para a main thread via sinal
            self.update_thumbnail_signal.emit(image)
        except Exception as e:
            print(f"Thumbnail error: {e}")

    def _apply_thumbnail_from_image(self, image):
        """Executa na main thread: converte QImage -> QPixmap com crop e cantos arredondados."""
        try:
            pixmap = QPixmap.fromImage(image)
            target_w = self.preview_frame.width() or 320
            target_h = self.preview_frame.height() or 180

            scaled = pixmap.scaled(target_w, target_h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if scaled.width() > target_w or scaled.height() > target_h:
                x = (scaled.width() - target_w) // 2
                y = (scaled.height() - target_h) // 2
                scaled = scaled.copy(x, y, target_w, target_h)

            rounded = QPixmap(target_w, target_h)
            rounded.fill(Qt.transparent)
            painter = QPainter(rounded)
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, target_w, target_h, 15, 15)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, scaled)
            painter.end()

            self._set_preview_pixmap(rounded)
        except Exception as e:
            print(f"Thumbnail render error: {e}")

    def _set_preview_pixmap(self, pixmap):
        self.preview_frame.setPixmap(pixmap)
        self.preview_frame.setText("")

    def load_thumbnail(self, url):
        """Compatível com chamadas legadas — redireciona para o método correto."""
        threading.Thread(target=self._load_thumbnail_bg, args=(url,), daemon=True).start()

    def load_manual_cover(self):
        url = self.cover_url_input.text().strip()
        if not url:
            return
        
        # Atualiza a URL nos metadados internos de acordo com o tipo atual verificado
        if getattr(self, 'is_spotify_url', False):
            self.spotify_thumbnail_url = url
        elif hasattr(self, 'youtube_info'):
            self.youtube_info['thumbnail'] = url
            
        threading.Thread(target=self._load_thumbnail_bg, args=(url,), daemon=True).start()

    def download_cover_only(self):
        url = self.cover_url_input.text().strip()
        if not url:
            return
        
        title = "capa"
        if getattr(self, 'is_spotify_url', False) and getattr(self, 'spotify_album_title', None):
            title = self.spotify_album_title
        elif hasattr(self, 'youtube_info') and self.youtube_info.get('title'):
            title = self.youtube_info['title']
            
        def run():
            self.download_cover_image(url, title)
            # Modifica o texto do botão com feedback na main thread
            QTimer.singleShot(0, lambda: self.btn_download_cover_only.setText("💾 Capa Salva!"))
            QTimer.singleShot(2000, lambda: self.btn_download_cover_only.setText("💾 Baixar Capa"))
            
        threading.Thread(target=run, daemon=True).start()

    def copy_cover_link(self):
        url = self.cover_url_input.text().strip()
        if not url:
            return
        
        clipboard = QApplication.clipboard()
        clipboard.setText(url)
        
        self.btn_copy_cover_link.setText("📋 Copiado!")
        QTimer.singleShot(2000, lambda: self.btn_copy_cover_link.setText("📋 Copiar Link"))


    def choose_directory(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Escolher Diretório", self.download_directory)
        if dir_path:
            self.download_directory = dir_path
            self.dir_input.setText(dir_path)

    def download_cover_image(self, thumbnail_url, album_title):
        """Salva a imagem de capa na pasta de download."""
        try:
            data = _fetch_image_bytes(thumbnail_url)
            safe_name = re.sub(r'[\\/*?:"<>|]', '', album_title)[:60]
            cover_path = os.path.join(self.download_directory, f"{safe_name}_cover.jpg")
            with open(cover_path, 'wb') as f:
                f.write(data)
            print(f"[Offstream] Capa salva: {cover_path}")
        except Exception as e:
            print(f"[Offstream] Erro ao salvar capa: {e}")

    def start_download(self):
        url = self.url_input.text()
        if not url and not self.spotify_songs:
            return

        formato = self.format_combo.currentText()
        qualidade = self.quality_combo.currentText()

        # ─── Spotify: Álbum / Playlist ────────────────────────────────────────
        if self.is_spotify_url and self.spotify_songs:
            if len(self.spotify_songs) == 1:
                # Música única - baixa direto sem dialog
                title = f"{self.spotify_songs[0].artist} - {self.spotify_songs[0].name}"
                item_widget = DownloadItemWidget(title, 0, "Preparando...")
                item_widget.url = self.spotify_songs[0].url
                item_widget.thumbnail_url = self.spotify_songs[0].cover_url
                item_widget.format_pref = formato
                item_widget.add_to_favorites_signal.connect(self._save_favorite)
                self.downloads_container_layout.addWidget(item_widget)
                threading.Thread(
                    target=self._execute_spotify_download,
                    args=(formato, item_widget, self.spotify_songs)
                ).start()
            else:
                # Álbum ou Playlist - abre o seletor de faixas
                tracks = [
                    {
                        'title': s.name,
                        'artist': ', '.join(s.artists) if hasattr(s, 'artists') and s.artists else getattr(s, 'artist', ''),
                        'duration': self._format_duration(getattr(s, 'duration', 0)),
                        '_song_obj': s
                    }
                    for s in self.spotify_songs
                ]
                album_title = getattr(self, 'spotify_album_title', 'Spotify')
                thumb_url = getattr(self, 'spotify_thumbnail_url', '')

                dialog = TrackSelectorDialog(album_title, tracks, thumb_url, parent=self)
                if dialog.exec() == QDialog.Accepted:
                    # Salvar capa se solicitado
                    if dialog.save_cover and thumb_url:
                        threading.Thread(
                            target=self.download_cover_image,
                            args=(thumb_url, album_title),
                            daemon=True
                        ).start()

                    selected_songs = [t['_song_obj'] for t in dialog.selected_tracks]
                    if not selected_songs:
                        return

                    dl_title = f"Spotify ({len(selected_songs)} faixa{'s' if len(selected_songs) != 1 else ''})"
                    item_widget = DownloadItemWidget(dl_title, 0, "Preparando...")
                    item_widget.url = selected_songs[0].url if len(selected_songs) == 1 else selected_songs[0].list_url
                    item_widget.thumbnail_url = thumb_url
                    item_widget.format_pref = formato
                    item_widget.add_to_favorites_signal.connect(self._save_favorite)
                    self.downloads_container_layout.addWidget(item_widget)
                    threading.Thread(
                        target=self._execute_spotify_download,
                        args=(formato, item_widget, selected_songs)
                    ).start()

        # ─── YouTube / yt-dlp: Playlist ───────────────────────────────────────
        else:
            yt_info = getattr(self, 'youtube_info', {})
            entries = [e for e in (yt_info.get('entries') or []) if e is not None]
            # Detecta playlist por _type OU por ter mais de 1 entry
            is_playlist = yt_info.get('_type') in ('playlist', 'multi_video') or len(entries) > 1

            if is_playlist and entries:
                # Monta lista de faixas para o seletor
                tracks = []
                for entry in entries:
                    if entry is None:
                        continue
                    dur_secs = entry.get('duration', 0) or 0
                    # Pega URL: tenta 'url', depois 'webpage_url', depois monta pelo ID
                    track_url = (entry.get('url') or entry.get('webpage_url') or '')
                    if track_url and not track_url.startswith('http'):
                        track_url = f'https://www.youtube.com/watch?v={track_url}'
                    if not track_url and entry.get('id'):
                        track_url = f'https://www.youtube.com/watch?v={entry["id"]}'

                    # Thumbnail da faixa individual
                    entry_thumb = entry.get('thumbnail', '')
                    if not entry_thumb and entry.get('thumbnails'):
                        bt = max(entry['thumbnails'],
                                 key=lambda t: (t.get('width', 0) or 0) * (t.get('height', 0) or 0),
                                 default=None)
                        entry_thumb = bt.get('url', '') if bt else ''

                    tracks.append({
                        'title': entry.get('title', 'Sem título'),
                        'artist': entry.get('uploader', entry.get('channel', '')),
                        'duration': self._format_duration(dur_secs),
                        'url': track_url,
                        'thumbnail': entry_thumb,
                    })

                playlist_title = yt_info.get('title', 'Playlist')
                thumb_url = yt_info.get('thumbnail', '')

                dialog = TrackSelectorDialog(playlist_title, tracks, thumb_url, parent=self)
                if dialog.exec() == QDialog.Accepted:
                    # Salvar capa se solicitado
                    if dialog.save_cover and thumb_url:
                        threading.Thread(
                            target=self.download_cover_image,
                            args=(thumb_url, playlist_title),
                            daemon=True
                        ).start()

                    selected = dialog.selected_tracks
                    if not selected:
                        return

                    self.is_cancelled = False
                    self.cancel_btn.setEnabled(True)
                    self.download_btn.setEnabled(False)

                    if self.download_pool is None:
                        self.download_pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.concurrent_downloads)
                        threading.Thread(target=self.process_download_queue, daemon=True).start()

                    for track in selected:
                        track_url = track.get('url', '')
                        if not track_url:
                            continue
                        item_widget = DownloadItemWidget(track['title'], 0, "Na fila")
                        item_widget.url = track_url
                        item_widget.thumbnail_url = track.get('thumbnail', '')
                        item_widget.format_pref = formato
                        item_widget.add_to_favorites_signal.connect(self._save_favorite)
                        self.downloads_container_layout.addWidget(item_widget)
                        self.active_downloads.append(item_widget)
                        self.download_queue.put((track_url, formato, qualidade))

            else:
                # Vídeo único (não é playlist) - baixa direto
                self.download_queue.put((url, formato, qualidade))

                item_widget = DownloadItemWidget("Aguardando...", 0, "Na fila")
                item_widget.url = url
                item_widget.thumbnail_url = yt_info.get('thumbnail', '') if yt_info else ''
                item_widget.format_pref = formato
                item_widget.add_to_favorites_signal.connect(self._save_favorite)
                self.downloads_container_layout.addWidget(item_widget)
                self.active_downloads.append(item_widget)

                self.is_cancelled = False
                self.cancel_btn.setEnabled(True)
                self.download_btn.setEnabled(False)

                if self.download_pool is None:
                    self.download_pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.concurrent_downloads)
                    threading.Thread(target=self.process_download_queue, daemon=True).start()

    def _format_duration(self, seconds):
        """Converte duração em segundos para string MM:SS."""
        try:
            seconds = int(seconds)
            return f"{seconds // 60}:{seconds % 60:02d}"
        except:
            return ""

    def process_download_queue(self):
        while True:
            try:
                url, formato, qualidade = self.download_queue.get(timeout=1)
                # Find the widget for this URL (simple matching)
                widget = next((w for w in self.active_downloads if getattr(w, 'url', '') == url), None)
                
                if widget:
                    self.download_pool.submit(self._download_worker, url, formato, qualidade, widget)
            except queue.Empty:
                continue
            except Exception as e:
                print(f"Queue error: {e}")

    def _download_worker(self, url, formato, qualidade, widget):
        try:
            print(f"\n[Offstream] Iniciando download: {url}")
            QTimer.singleShot(0, lambda: widget.status_lbl.setText("Baixando..."))
            
            # Configure Options
            ydl_opts = {
                'format': self._get_format_string(formato, qualidade),
                'outtmpl': os.path.join(self.download_directory, '%(title)s.%(ext)s'),
                'progress_hooks': [lambda d: self._progress_hook(d, widget)],
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': True, # Skip unavailable videos
                'logger': MyLogger(), # Use custom logger
            }
            
            # Audio conversion options
            postprocessors = self._build_postprocessors(formato, qualidade)
            if postprocessors:
                ydl_opts['postprocessors'] = postprocessors
            
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                
                if info:
                    title = info.get('title', 'Video')
                    QTimer.singleShot(0, lambda: widget.title_lbl.setText(title))
                    QTimer.singleShot(0, lambda: widget.set_progress(100))
                    QTimer.singleShot(0, lambda: widget.status_lbl.setText("Concluído"))
                    print(f"[Offstream] Download concluído: {title}")
                    
                    # File path resolution
                    prepared_filename = ydl.prepare_filename(info)
                    if formato in ["MP3", "WAV"]:
                        target_ext = formato.lower()
                        base, _ = os.path.splitext(prepared_filename)
                        file_path = f"{base}.{target_ext}"
                    elif "opus" in formato.lower():
                        base, _ = os.path.splitext(prepared_filename)
                        file_path = f"{base}.opus"
                    elif "aac" in formato.lower():
                        base, _ = os.path.splitext(prepared_filename)
                        file_path = f"{base}.m4a"
                    else:
                        file_path = prepared_filename
                        
                    thumb_url = info.get('thumbnail', '')
                    self._save_history_entry(
                        title=title,
                        formato=formato,
                        qualidade=qualidade,
                        file_path=file_path,
                        thumbnail_url=thumb_url,
                        url=url,
                        source="YouTube"
                    )
                else:
                    # Video unavailable (handled by logger)
                    QTimer.singleShot(0, lambda: widget.status_lbl.setText("Indisponível"))
            
        except Exception as e:
            # Critical errors not caught by ignoreerrors
            error_msg = str(e)
            QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {error_msg[:20]}..."))
            print(f"Download Critical Error: {e}")
        finally:
            if widget in self.active_downloads:
                self.active_downloads.remove(widget)

    def _progress_hook(self, d, widget):
        if self.is_cancelled:
            raise Exception("Download Cancelado")

        if d['status'] == 'downloading':
            try:
                p = d.get('_percent_str', '0%').replace('%', '')
                progress = float(p)
                QTimer.singleShot(0, lambda: widget.set_progress(int(progress)))
                
                # Print progress to terminal periodically (e.g. every 10%) or just update line
                if int(progress) % 10 == 0:
                    sys.stdout.write(f"\r[Offstream] Baixando: {int(progress)}%")
                    sys.stdout.flush()
            except:
                pass
        elif d['status'] == 'finished':
            sys.stdout.write(f"\r[Offstream] Baixando: 100%\n")
            QTimer.singleShot(0, lambda: widget.set_progress(100))
            QTimer.singleShot(0, lambda: widget.status_lbl.setText("Processando..."))

    def on_format_changed(self, formato):
        self.quality_combo.clear()
        if formato in ["MP4", "WEBM"]:
            self.quality_combo.setEnabled(True)
            self.quality_combo.addItems(["Alta (1080p)", "Média (720p)", "Baixa (480p)"])
        elif formato in ["Opus (Melhor)", "AAC 256k"]:
            self.quality_combo.setEnabled(False)
            self.quality_combo.addItems(["Melhor disponível"])
        elif formato in ["MP3", "WAV"]:
            self.quality_combo.setEnabled(True)
            self.quality_combo.addItems(["320k", "192k", "128k"])

    def _get_format_string(self, formato, qualidade):
        q = qualidade.lower()
        fmt = formato.lower()
        if 'mp4' in fmt:
            if 'média' in q or 'media' in q or '720' in q:
                return 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
            elif 'baixa' in q or 'low' in q or '480' in q:
                return 'bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
            else:  # Alta / padrão
                return 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
        elif 'webm' in fmt:
            if 'média' in q or 'media' in q or '720' in q:
                return 'bestvideo[height<=720][ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
            elif 'baixa' in q or 'low' in q or '480' in q:
                return 'bestvideo[height<=480][ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
            else:
                return 'bestvideo[ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
        else: # Audio only (MP3, WAV, Opus, AAC)
            return 'bestaudio/best'

    def _build_postprocessors(self, formato, qualidade):
        fmt = formato.lower()
        q = qualidade.lower()
        if 'mp3' in fmt:
            if '320' in q:
                pq = '320'
            elif '128' in q:
                pq = '128'
            else:
                pq = '192'
            return [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': pq,
            }]
        elif 'wav' in fmt:
            return [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
            }]
        elif 'opus' in fmt:
            return [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'opus',
            }]
        elif 'aac' in fmt:
            return [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'm4a',
                'preferredquality': '256',
            }]
        return []

    def _execute_spotify_download(self, formato, widget, songs):
        """Executa o download das músicas do Spotify.
        
        Args:
            formato: formato de saída selecionado pelo usuário
            widget: widget de UI para atualização de progresso
            songs: lista de objetos Song do spotdl para baixar
        """
        try:
            from spotdl import Spotdl
            from spotdl.utils.config import DEFAULT_CONFIG
 
            QTimer.singleShot(0, lambda: widget.status_lbl.setText("Inicializando SpotDL..."))
 
            audio_format = "mp3"
            if "wav" in formato.lower():
                audio_format = "wav"
            elif "opus" in formato.lower():
                audio_format = "opus"
            elif "aac" in formato.lower():
                audio_format = "m4a"
 
            downloader_settings = {
                'output': self.download_directory,
                'format': audio_format,
                'ffmpeg': 'ffmpeg',
            }

            spotdl = Spotdl(
                client_id=SPOTIFY_CLIENT_ID,
                client_secret=SPOTIFY_CLIENT_SECRET,
                downloader_settings=downloader_settings
            )

            total = len(songs)

            for i, song in enumerate(songs, 1):
                msg = f"Baixando {i}/{total}: {song.name}"
                progress = int((i - 1) / total * 100)

                QTimer.singleShot(0, lambda m=msg, p=progress: (
                    widget.status_lbl.setText(m),
                    widget.set_progress(p)
                ))

                try:
                    res = spotdl.download(song)
                    if isinstance(res, tuple) and len(res) == 2:
                        song_obj, path_obj = res
                        if path_obj:
                            file_path = str(path_obj)
                            self._save_history_entry(
                                title=f"{song.artist} - {song.name}",
                                formato=formato,
                                qualidade="Melhor disponível",
                                file_path=file_path,
                                thumbnail_url=song.cover_url,
                                url=song.url,
                                source="Spotify"
                            )
                except Exception as e:
                    print(f"[Offstream] Erro ao baixar '{song.name}': {e}")

            QTimer.singleShot(0, lambda: widget.set_progress(100))
            QTimer.singleShot(0, lambda: widget.status_lbl.setText("Download Spotify Concluído"))

        except Exception as e:
            QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {str(e)[:20]}"))

    def cancel_download(self):
        self.is_cancelled = True
        self.cancel_btn.setEnabled(False)
        self.download_btn.setEnabled(True) # Re-enable in case they want to start again
        with self.download_queue.mutex:
            self.download_queue.queue.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MediaDownloaderPro()
    window.show()
    sys.exit(app.exec())
