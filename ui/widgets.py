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
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2d2d3d, stop:1 #1e1e2e);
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


from utils import format_bytes, format_speed, format_eta


class DownloadItemWidget(QFrame):
    add_to_favorites_signal = Signal(dict)
    cancel_requested = Signal(str)
    open_folder_signal = Signal(str)

    def __init__(self, title, task_id="", progress=0, status="Na fila", artist="", album="", source="YouTube", parent=None):
        super().__init__(parent)
        self.task_id = task_id
        self.title = title
        self.artist = artist
        self.album = album
        self.url = ""
        self.file_path = ""
        self.thumbnail_url = ""
        self.format_pref = ""
        
        self.setMinimumHeight(86)
        self.setObjectName("DownloadItemWidget")
        self.setStyleSheet("""
            QFrame#DownloadItemWidget {
                background-color: #20202e;
                border-radius: 12px;
                border: 1px solid #2d2d3d;
                margin-bottom: 8px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        # Ícone de mídia
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(40, 40)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setStyleSheet("background-color: #272738; border-radius: 20px; font-size: 18px;")
        if source == "Spotify":
            self.icon_lbl.setText("🎵")
        else:
            self.icon_lbl.setText("▶️")
        layout.addWidget(self.icon_lbl)

        # Informações principais e progresso
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        # Linha 1: Título
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: white;")
        self.title_lbl.setWordWrap(True)
        info_layout.addWidget(self.title_lbl)

        # Linha 2: Subtítulo (Artista • Álbum)
        sub_text = f"{artist} • {album}" if artist and album else (artist or album or "")
        self.sub_lbl = QLabel(sub_text)
        self.sub_lbl.setStyleSheet("color: #8c8c9c; font-size: 11px;")
        if not sub_text:
            self.sub_lbl.setVisible(False)
        info_layout.addWidget(self.sub_lbl)

        # Linha 3: QProgressBar nativo com estilo moderno
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(5)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(progress)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #2c2c3d;
                border-radius: 2px;
                border: none;
            }
            QProgressBar::chunk {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4a90e2, stop:1 #357abd);
                border-radius: 2px;
            }
        """)
        info_layout.addWidget(self.progress_bar)

        # Linha 4: Métricas detalhadas (Porcentagem, Velocidade, Tamanho, ETA)
        self.metrics_lbl = QLabel(f"{progress}% • Inicializando...")
        self.metrics_lbl.setStyleSheet("color: #727282; font-size: 11px;")
        info_layout.addWidget(self.metrics_lbl)

        layout.addLayout(info_layout, 1)

        # Ações do lado direito
        actions_layout = QVBoxLayout()
        actions_layout.setAlignment(Qt.AlignCenter)
        actions_layout.setSpacing(6)

        # Status badge
        self.status_badge = QLabel(status)
        self.status_badge.setAlignment(Qt.AlignCenter)
        self.status_badge.setStyleSheet("""
            background-color: #272738;
            color: #4a90e2;
            font-size: 11px;
            font-weight: bold;
            padding: 3px 8px;
            border-radius: 6px;
        """)
        actions_layout.addWidget(self.status_badge)

        btns_row = QHBoxLayout()
        btns_row.setSpacing(6)

        # Botão abrir pasta (inicialmente oculto)
        self.btn_folder = QPushButton("📂")
        self.btn_folder.setFixedSize(28, 28)
        self.btn_folder.setCursor(Qt.PointingHandCursor)
        self.btn_folder.setToolTip("Abrir pasta do arquivo")
        self.btn_folder.setStyleSheet("QPushButton { background-color: #353545; border-radius: 6px; font-size: 13px; } QPushButton:hover { background-color: #454555; }")
        self.btn_folder.setVisible(False)
        self.btn_folder.clicked.connect(lambda: self.open_folder_signal.emit(self.file_path))
        btns_row.addWidget(self.btn_folder)

        # Botão cancelar individual
        self.btn_cancel = QPushButton("✕")
        self.btn_cancel.setFixedSize(28, 28)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setToolTip("Cancelar este download")
        self.btn_cancel.setStyleSheet("QPushButton { background-color: #353545; border-radius: 6px; color: #e06060; font-size: 12px; font-weight: bold; } QPushButton:hover { background-color: #e05050; color: white; }")
        self.btn_cancel.clicked.connect(lambda: self.cancel_requested.emit(self.task_id))
        btns_row.addWidget(self.btn_cancel)

        # Botão favorito
        self.fav_btn = QPushButton("⭐")
        self.fav_btn.setFixedSize(28, 28)
        self.fav_btn.setCursor(Qt.PointingHandCursor)
        self.fav_btn.setToolTip("Adicionar aos Favoritos")
        self.fav_btn.setStyleSheet("QPushButton { background: transparent; font-size: 14px; border: none; } QPushButton:hover { background-color: rgba(255,255,255,0.08); border-radius: 6px; }")
        self.fav_btn.clicked.connect(self.add_to_favorites)
        btns_row.addWidget(self.fav_btn)

        actions_layout.addLayout(btns_row)
        layout.addLayout(actions_layout)

    def add_to_favorites(self):
        data = {
            "titulo": self.title_lbl.text(),
            "artista": self.artist,
            "album": self.album,
            "url": self.url,
            "thumbnail": self.thumbnail_url,
            "formato_preferido": self.format_pref
        }
        self.add_to_favorites_signal.emit(data)

    def set_progress(self, value):
        self.progress_bar.setValue(value)
        if value >= 100:
            self.set_status("Concluído")

    def update_metrics(self, downloaded_bytes: int, total_bytes: int, speed: float, eta: float, stage: str = ""):
        pct = int(downloaded_bytes / total_bytes * 100) if total_bytes > 0 else 0
        pct = min(100, max(0, pct))
        self.progress_bar.setValue(pct)

        speed_str = format_speed(speed)
        eta_str = format_eta(eta)
        down_str = format_bytes(downloaded_bytes)
        tot_str = format_bytes(total_bytes)

        if total_bytes > 0:
            metrics_text = f"{pct}% • {speed_str} • {down_str} de {tot_str} • ETA: {eta_str}"
        elif downloaded_bytes > 0:
            metrics_text = f"{speed_str} • {down_str} baixados"
        else:
            metrics_text = f"{pct}% • Aguardando dados..."

        self.metrics_lbl.setText(metrics_text)

    def set_status(self, status_msg: str):
        self.status_badge.setText(status_msg)
        if "conclu" in status_msg.lower():
            self.status_badge.setStyleSheet("background-color: #1e3525; color: #44bb66; font-size: 11px; font-weight: bold; padding: 3px 8px; border-radius: 6px;")
            self.btn_cancel.setVisible(False)
            self.btn_folder.setVisible(True)
            self.progress_bar.setValue(100)
        elif "cancel" in status_msg.lower():
            self.status_badge.setStyleSheet("background-color: #382525; color: #e06060; font-size: 11px; font-weight: bold; padding: 3px 8px; border-radius: 6px;")
            self.btn_cancel.setEnabled(False)
        elif "erro" in status_msg.lower():
            self.status_badge.setStyleSheet("background-color: #382020; color: #ff5555; font-size: 11px; font-weight: bold; padding: 3px 8px; border-radius: 6px;")
            self.btn_cancel.setEnabled(False)

    def set_finished(self, file_path: str, metadata: dict):
        self.file_path = file_path
        if metadata:
            if metadata.get('title'):
                self.title_lbl.setText(metadata['title'])
            if metadata.get('artist') or metadata.get('album'):
                art = metadata.get('artist', '')
                alb = metadata.get('album', '')
                self.artist = art
                self.album = alb
                sub = f"{art} • {alb}" if art and alb else (art or alb)
                self.sub_lbl.setText(sub)
                self.sub_lbl.setVisible(True)

        self.set_status("Concluído")
        self.metrics_lbl.setText("Download concluído com sucesso")

    def set_error(self, error_msg: str):
        self.set_status("Erro")
        self.metrics_lbl.setText(f"Erro: {error_msg[:45]}")
