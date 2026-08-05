import threading
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QFrame, QProgressBar)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPixmap, QImage, QPainter, QPainterPath

from utils import _fetch_image_bytes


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
            self.thumb_lbl.setText("🖼️")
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
        
        self.status_lbl = QLabel(status)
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
        width = self.width() if self.width() > 0 else 400
        fill_width = int(width * (value / 100))
        self.progress_fill.setFixedWidth(fill_width)
        if value < 100:
            self.status_lbl.setText(f"{value}%")
        else:
            self.status_lbl.setText("Concluído")
