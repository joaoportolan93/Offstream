import sys
import os
import re
import threading
import queue
import concurrent.futures

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QFrame, QStackedWidget, QListWidget, QListWidgetItem,
                               QComboBox, QSlider, QScrollArea, QFileDialog, QDialog)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPixmap, QImage, QPainter, QPainterPath

from config import THEME_VARIABLES, GLOBAL_QSS_TEMPLATE
from utils import _fetch_image_bytes, open_file_folder, format_duration
from ui.widgets import ModernNavBar, HistoryItemRow, FavoriteItemRow, DownloadItemWidget
from ui.dialogs import TrackSelectorDialog
from downloaders.spotify_downloader import fetch_spotify_info, execute_spotify_download
from downloaders.youtube_downloader import fetch_youtube_info, execute_youtube_download
import storage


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
        
        # Logic Variables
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
        self.download_btn.setEnabled(False)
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

    def setup_connections(self):
        self.navbar.btn_home.clicked.connect(lambda: self.switch_tab(0))
        self.navbar.btn_history.clicked.connect(lambda: self.switch_tab(1))
        self.navbar.btn_favorites.clicked.connect(lambda: self.switch_tab(2))
        self.navbar.btn_settings.clicked.connect(lambda: self.switch_tab(3))
        
        self.update_video_info_signal.connect(self.update_video_info_ui)
        self.update_spotify_info_signal.connect(self.update_spotify_info_ui)
        self.update_thumbnail_signal.connect(self._apply_thumbnail_from_image)
        
        self.clear_btn.clicked.connect(self.clear_history)

    def switch_tab(self, index):
        self.content_area.setCurrentIndex(index)
        buttons = [self.navbar.btn_home, self.navbar.btn_history, self.navbar.btn_favorites, self.navbar.btn_settings]
        for i, btn in enumerate(buttons):
            btn.setChecked(i == index)
            
        if index == 1:
            self._load_history()
        elif index == 2:
            self._load_favorites()

    def apply_theme(self, theme_name):
        self.current_theme = theme_name
        self.dark_theme = (theme_name == "dark")
        colors = THEME_VARIABLES[theme_name]
        compiled_qss = GLOBAL_QSS_TEMPLATE.format(**colors)
        self.setStyleSheet(compiled_qss)

    def _load_settings(self):
        settings = storage.load_settings(self.settings_lock)
        self.download_directory = settings["download_directory"]
        self.dark_theme = settings["dark_theme"]
        self.concurrent_downloads = settings["concurrent_downloads"]

    def _save_settings(self):
        data = {
            "download_directory": self.download_directory,
            "dark_theme": self.dark_theme,
            "concurrent_downloads": self.concurrent_downloads
        }
        storage.save_settings(data, self.settings_lock)

    def _load_history(self):
        history_data = storage.load_history(self.history_lock)
        self.history_list.clear()
        for entry in reversed(history_data):
            item = QListWidgetItem(self.history_list)
            row_widget = HistoryItemRow(entry)
            row_widget.add_to_favorites_signal.connect(self._save_favorite)
            row_widget.open_folder_signal.connect(open_file_folder)
            
            item.setSizeHint(row_widget.sizeHint())
            self.history_list.addItem(item)
            self.history_list.setItemWidget(item, row_widget)

    def _save_history_entry(self, title, formato, qualidade, file_path, thumbnail_url, url, source, status="Concluído"):
        storage.save_history_entry(title, formato, qualidade, file_path, thumbnail_url, url, source, self.history_lock, status)
        QTimer.singleShot(0, lambda: self._load_history())

    def clear_history(self):
        storage.clear_history(self.history_lock)
        self._load_history()

    def _load_favorites(self):
        favorites_data = storage.load_favorites(self.favorites_lock)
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
        if storage.save_favorite(data, self.favorites_lock):
            self._load_favorites()

    def _remove_favorite(self, data):
        storage.remove_favorite(data, self.favorites_lock)
        self._load_favorites()

    def quick_redownload(self, url):
        self.url_input.setText(url)
        self.switch_tab(0)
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

    def check_url(self):
        url = self.url_input.text()
        if not url: return

        self.download_btn.setEnabled(False)
        self.preview_frame.setText("Verificando...")
        self.preview_frame.setPixmap(QPixmap())
        self.manual_cover_panel.setVisible(False)

        if "spotify.com" in url:
            self.is_spotify_url = True
            def _spot_worker():
                info = fetch_spotify_info(url)
                if info:
                    self.update_spotify_info_signal.emit(info)
            threading.Thread(target=_spot_worker, daemon=True).start()
        else:
            self.is_spotify_url = False
            def _yt_worker():
                info = fetch_youtube_info(url)
                if info:
                    self.update_video_info_signal.emit(info)
            threading.Thread(target=_yt_worker, daemon=True).start()

    def update_video_info_ui(self, info):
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
        try:
            data = _fetch_image_bytes(url)
            image = QImage()
            image.loadFromData(data)
            if image.isNull():
                print(f"[Thumb] Imagem nula para: {url}")
                return
            self.update_thumbnail_signal.emit(image)
        except Exception as e:
            print(f"Thumbnail error: {e}")

    def _apply_thumbnail_from_image(self, image):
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

    def load_manual_cover(self):
        url = self.cover_url_input.text().strip()
        if not url:
            return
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
                title = f"{self.spotify_songs[0].artist} - {self.spotify_songs[0].name}"
                item_widget = DownloadItemWidget(title, 0, "Preparando...")
                item_widget.url = self.spotify_songs[0].url
                item_widget.thumbnail_url = self.spotify_songs[0].cover_url
                item_widget.format_pref = formato
                item_widget.add_to_favorites_signal.connect(self._save_favorite)
                self.downloads_container_layout.addWidget(item_widget)
                threading.Thread(
                    target=execute_spotify_download,
                    args=(formato, item_widget, self.spotify_songs, self.download_directory, self._save_history_entry)
                ).start()
            else:
                tracks = [
                    {
                        'title': s.name,
                        'artist': ', '.join(s.artists) if hasattr(s, 'artists') and s.artists else getattr(s, 'artist', ''),
                        'duration': format_duration(getattr(s, 'duration', 0)),
                        '_song_obj': s
                    }
                    for s in self.spotify_songs
                ]
                album_title = getattr(self, 'spotify_album_title', 'Spotify')
                thumb_url = getattr(self, 'spotify_thumbnail_url', '')

                dialog = TrackSelectorDialog(album_title, tracks, thumb_url, parent=self)
                if dialog.exec() == QDialog.Accepted:
                    if dialog.save_cover and thumb_url:
                        threading.Thread(
                            target=self.download_cover_image,
                            args=(thumb_url, album_title),
                            daemon=True
                        ).start()

                    selected_songs = [t['_song_obj'] for t in dialog.selected_tracks]
                    if not selected_songs:
                        return

                    # Extrai os números originais das faixas no álbum
                    track_numbers = [t.get('track_number') for t in dialog.selected_tracks]
                    # Se todos são None (faixa sem posição), usa None para não numerar
                    if all(n is None for n in track_numbers):
                        track_numbers = None

                    dl_title = f"Spotify ({len(selected_songs)} faixa{'s' if len(selected_songs) != 1 else ''})"
                    item_widget = DownloadItemWidget(dl_title, 0, "Preparando...")
                    item_widget.url = selected_songs[0].url if len(selected_songs) == 1 else selected_songs[0].list_url
                    item_widget.thumbnail_url = thumb_url
                    item_widget.format_pref = formato
                    item_widget.add_to_favorites_signal.connect(self._save_favorite)
                    self.downloads_container_layout.addWidget(item_widget)
                    threading.Thread(
                        target=execute_spotify_download,
                        args=(formato, item_widget, selected_songs, self.download_directory, self._save_history_entry),
                        kwargs={'track_numbers': track_numbers}
                    ).start()

        # ─── YouTube / yt-dlp: Playlist ───────────────────────────────────────
        else:
            yt_info = getattr(self, 'youtube_info', {})
            entries = [e for e in (yt_info.get('entries') or []) if e is not None]
            is_playlist = yt_info.get('_type') in ('playlist', 'multi_video') or len(entries) > 1

            if is_playlist and entries:
                tracks = []
                for entry in entries:
                    if entry is None:
                        continue
                    dur_secs = entry.get('duration', 0) or 0
                    track_url = (entry.get('url') or entry.get('webpage_url') or '')
                    if track_url and not track_url.startswith('http'):
                        track_url = f'https://www.youtube.com/watch?v={track_url}'
                    if not track_url and entry.get('id'):
                        track_url = f'https://www.youtube.com/watch?v={entry["id"]}'

                    entry_thumb = entry.get('thumbnail', '')
                    if not entry_thumb and entry.get('thumbnails'):
                        bt = max(entry['thumbnails'],
                                 key=lambda t: (t.get('width', 0) or 0) * (t.get('height', 0) or 0),
                                 default=None)
                        entry_thumb = bt.get('url', '') if bt else ''

                    tracks.append({
                        'title': entry.get('title', 'Sem título'),
                        'artist': entry.get('uploader', entry.get('channel', '')),
                        'duration': format_duration(dur_secs),
                        'url': track_url,
                        'thumbnail': entry_thumb,
                    })

                playlist_title = yt_info.get('title', 'Playlist')
                thumb_url = yt_info.get('thumbnail', '')

                dialog = TrackSelectorDialog(playlist_title, tracks, thumb_url, parent=self)
                if dialog.exec() == QDialog.Accepted:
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

                    total_selected = len(selected)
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
                        # Inclui número da faixa original e total na fila
                        self.download_queue.put((
                            track_url, formato, qualidade,
                            track.get('track_number'),  # posição original no álbum
                            total_selected              # total de faixas selecionadas
                        ))

            else:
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

    def process_download_queue(self):
        while True:
            try:
                item = self.download_queue.get(timeout=1)
                # Suporta itens com ou sem numeração de faixa
                if len(item) == 5:
                    url, formato, qualidade, track_number, total_tracks = item
                else:
                    url, formato, qualidade = item
                    track_number = None
                    total_tracks = None

                widget = next((w for w in self.active_downloads if getattr(w, 'url', '') == url), None)

                if widget:
                    self.download_pool.submit(
                        self._download_worker, url, formato, qualidade, widget, track_number, total_tracks
                    )
            except queue.Empty:
                continue
            except Exception as e:
                print(f"Queue error: {e}")

    def _download_worker(self, url, formato, qualidade, widget, track_number=None, total_tracks=None):
        try:
            execute_youtube_download(
                url=url,
                formato=formato,
                qualidade=qualidade,
                widget=widget,
                download_directory=self.download_directory,
                is_cancelled_fn=lambda: self.is_cancelled,
                save_history_callback=self._save_history_entry,
                track_number=track_number,
                total_tracks=total_tracks
            )
        finally:
            if widget in self.active_downloads:
                self.active_downloads.remove(widget)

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

    def cancel_download(self):
        self.is_cancelled = True
        self.cancel_btn.setEnabled(False)
        self.download_btn.setEnabled(True)
        with self.download_queue.mutex:
            self.download_queue.queue.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MediaDownloaderPro()
    window.show()
    sys.exit(app.exec())
