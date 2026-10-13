import sys
import os
import re
import threading
import logging

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QFrame, QStackedWidget, QListWidget, QListWidgetItem,
                               QComboBox, QSlider, QScrollArea, QFileDialog, QDialog,
                               QSystemTrayIcon, QMenu)
from PySide6.QtCore import Qt, Signal, QTimer, QLockFile
from PySide6.QtGui import QPixmap, QImage, QPainter, QPainterPath, QIcon, QAction

from config import THEME_VARIABLES, GLOBAL_QSS_TEMPLATE
from utils import _fetch_image_bytes, open_file_folder, format_duration, is_url, create_desktop_shortcut, get_resource_path
from ui.widgets import ModernNavBar, HistoryItemRow, FavoriteItemRow, DownloadItemWidget
from ui.dialogs import TrackSelectorDialog
from ui.pages import HomePage, HistoryPage, FavoritesPage, SettingsPage
from download_manager import DownloadManager, DownloadTask
from downloaders.spotify_downloader import fetch_spotify_info
from downloaders.youtube_downloader import fetch_youtube_info, search_youtube
import storage

logger = logging.getLogger("offstream")


class MediaDownloaderPro(QMainWindow):
    update_video_info_signal = Signal(dict)
    update_spotify_info_signal = Signal(dict)
    update_thumbnail_signal = Signal(QImage)
    url_check_error_signal = Signal(str)
    search_results_signal = Signal(list, str)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Offstream Pro")
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)
        self._is_force_quitting = False
        self.setup_tray_icon()
        
        # Locks
        self.history_lock = threading.Lock()
        self.favorites_lock = threading.Lock()
        self.settings_lock = threading.Lock()
        
        # Logic Variables
        self.is_spotify_url = False
        self.spotify_songs = None
        self.download_directory = os.path.join(os.path.expanduser("~"), "Downloads")
        self.current_verified_url = ""
        # Maps task_id -> DownloadItemWidget
        self.task_widgets: dict[str, DownloadItemWidget] = {}

        # Load persistent configurations
        self._load_settings()

        # Download Manager Centralizado
        self.download_manager = DownloadManager(concurrent_downloads=self.concurrent_downloads, parent=self)
        self.download_manager.task_started.connect(self._on_task_started)
        self.download_manager.task_progress.connect(self._on_task_progress)
        self.download_manager.task_status.connect(self._on_task_status)
        self.download_manager.task_finished.connect(self._on_task_finished)
        self.download_manager.task_error.connect(self._on_task_error)
        self.download_manager.task_cancelled.connect(self._on_task_cancelled)
        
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
        
        # Inicialização das Páginas Modulares
        self.home_page = HomePage(download_directory=self.download_directory, parent=self)
        self.history_page = HistoryPage(parent=self)
        self.favorites_page = FavoritesPage(parent=self)
        self.settings_page = SettingsPage(parent=self)

        self.content_area.addWidget(self.home_page)
        self.content_area.addWidget(self.history_page)
        self.content_area.addWidget(self.favorites_page)
        self.content_area.addWidget(self.settings_page)

        # Mapeamento de referências para compatibilidade direta de lógica
        self.url_input = self.home_page.url_input
        self.preview_frame = self.home_page.preview_frame
        self.manual_cover_panel = self.home_page.manual_cover_panel
        self.cover_url_input = self.home_page.cover_url_input
        self.btn_load_manual_cover = self.home_page.btn_load_manual_cover
        self.btn_download_cover_only = self.home_page.btn_download_cover_only
        self.btn_copy_cover_link = self.home_page.btn_copy_cover_link
        self.format_combo = self.home_page.format_combo
        self.quality_combo = self.home_page.quality_combo
        self.dir_input = self.home_page.dir_input
        self.download_btn = self.home_page.download_btn
        self.cancel_btn = self.home_page.cancel_btn
        self.downloads_scroll_area = self.home_page.downloads_scroll_area
        self.downloads_container = self.home_page.downloads_container
        self.downloads_container_layout = self.home_page.downloads_container_layout

        self.history_list = self.history_page.history_list
        self.clear_btn = self.history_page.clear_btn

        self.favorites_list = self.favorites_page.favorites_list

        self.settings_dir_input = self.settings_page.settings_dir_input
        self.settings_dir_btn = self.settings_page.settings_dir_btn
        self.settings_concurrent_slider = self.settings_page.settings_concurrent_slider
        self.settings_concurrent_val_lbl = self.settings_page.settings_concurrent_val_lbl
        self.create_shortcut_btn = self.settings_page.create_shortcut_btn
        self.settings_save_btn = self.settings_page.settings_save_btn

        self.setup_connections()

        # Aplica configurações carregadas na UI
        self.settings_dir_input.setText(self.download_directory)
        self.dir_input.setText(self.download_directory)
        self.settings_concurrent_slider.setValue(self.concurrent_downloads)
        self.on_format_changed(self.format_combo.currentText())

        # Carrega histórico e favoritos
        self._load_history()
        self._load_favorites()

        # Aplica tema escuro na inicialização
        self.apply_theme("dark")
        self.navbar.btn_home.setChecked(True)

    def setup_connections(self):
        # Conexões da Barra de Navegação
        self.navbar.btn_home.clicked.connect(lambda: self.switch_tab(0))
        self.navbar.btn_history.clicked.connect(lambda: self.switch_tab(1))
        self.navbar.btn_favorites.clicked.connect(lambda: self.switch_tab(2))
        self.navbar.btn_settings.clicked.connect(lambda: self.switch_tab(3))

        # Conexões da Página Inicial
        self.home_page.url_input.returnPressed.connect(self.check_url)
        self.home_page.verify_btn.clicked.connect(self.check_url)
        self.home_page.btn_load_manual_cover.clicked.connect(self.load_manual_cover)
        self.home_page.btn_download_cover_only.clicked.connect(self.download_cover_only)
        self.home_page.btn_copy_cover_link.clicked.connect(self.copy_cover_link)
        self.home_page.format_combo.currentTextChanged.connect(self.on_format_changed)
        self.home_page.dir_btn.clicked.connect(self.choose_directory)
        self.home_page.download_btn.clicked.connect(self.start_download)
        self.home_page.cancel_btn.clicked.connect(self.cancel_download)

        # Conexões da Página de Configurações
        self.settings_page.settings_dir_btn.clicked.connect(self.choose_settings_directory)
        self.settings_page.create_shortcut_btn.clicked.connect(self._on_create_shortcut_clicked)
        self.settings_page.settings_save_btn.clicked.connect(self.save_settings_from_ui)

        # Conexões da Página de Histórico
        self.history_page.clear_btn.clicked.connect(self.clear_history)

        # Sinais da Lógica
        self.update_video_info_signal.connect(self.update_video_info_ui)
        self.update_spotify_info_signal.connect(self.update_spotify_info_ui)
        self.update_thumbnail_signal.connect(self._apply_thumbnail_from_image)
        self.url_check_error_signal.connect(self.on_url_check_error)
        self.search_results_signal.connect(self._on_search_results)

    def on_url_check_error(self, err_msg):
        self.preview_frame.setText(f"⚠️ {err_msg}")
        self.download_btn.setEnabled(False)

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
        self.download_manager.set_concurrent_downloads(self.concurrent_downloads)
        logger.info(f"[Settings] Configurações salvas. Downloads simultâneos: {self.concurrent_downloads}")

    def check_url(self):
        raw_text = self.url_input.text().strip()
        if not raw_text:
            return

        # Detecção inteligente: URL vs Termo de busca
        if not is_url(raw_text):
            self._start_search(raw_text)
            return

        # Garante esquema http/https se for URL sem esquema
        url = raw_text
        if not url.startswith(('http://', 'https://')):
            url = f"https://{url}"
            self.url_input.setText(url)

        self.current_verified_url = url
        self.download_btn.setEnabled(False)
        self.preview_frame.setText("Verificando...")
        self.preview_frame.setPixmap(QPixmap())
        self.manual_cover_panel.setVisible(False)

        if "spotify.com" in url:
            self.is_spotify_url = True
            def _spot_worker():
                try:
                    info = fetch_spotify_info(url)
                    if info:
                        self.update_spotify_info_signal.emit(info)
                    else:
                        self.url_check_error_signal.emit("Nenhuma faixa encontrada no Spotify.")
                except Exception as e:
                    self.url_check_error_signal.emit(f"Erro no Spotify: {e}")
            threading.Thread(target=_spot_worker, daemon=True).start()
        else:
            self.is_spotify_url = False
            def _yt_worker():
                try:
                    info = fetch_youtube_info(url)
                    if info:
                        self.update_video_info_signal.emit(info)
                    else:
                        self.url_check_error_signal.emit("Vídeo ou playlist não encontrado.")
                except Exception as e:
                    self.url_check_error_signal.emit(f"Erro ao verificar: {e}")
            threading.Thread(target=_yt_worker, daemon=True).start()

    def _start_search(self, query: str):
        self.preview_frame.setText(f"🔍 Buscando '{query[:28]}'...")
        self.preview_frame.setPixmap(QPixmap())
        self.download_btn.setEnabled(False)
        self.manual_cover_panel.setVisible(False)

        def _search_worker():
            try:
                results = search_youtube(query, limit=5)
                self.search_results_signal.emit(results, query)
            except Exception as e:
                logger.error(f"[Busca] Erro na busca: {e}")
                self.url_check_error_signal.emit(f"Erro na busca: {e}")

        threading.Thread(target=_search_worker, daemon=True).start()

    def _on_search_results(self, results: list, query: str):
        if not results:
            self.url_check_error_signal.emit(f"Nenhum resultado para: '{query}'")
            return

        tracks = []
        for entry in results:
            tracks.append({
                'title': entry.get('title', 'Sem título'),
                'artist': entry.get('artist', ''),
                'duration': entry.get('duration', ''),
                'url': entry.get('url', ''),
                'thumbnail': entry.get('thumbnail', ''),
                'raw_entry': entry.get('raw_entry', entry),
            })

        first_thumb = tracks[0].get('thumbnail') if tracks else None
        dialog = TrackSelectorDialog(
            f"Busca: {query}",
            tracks,
            thumbnail_url=first_thumb,
            single_select=True,
            parent=self
        )

        if dialog.exec() == QDialog.Accepted and dialog.selected_tracks:
            chosen = dialog.selected_tracks[0]
            chosen_url = chosen.get('url', '')
            if chosen_url:
                self.url_input.setText(chosen_url)
                self.current_verified_url = chosen_url
                self.is_spotify_url = False
                self.youtube_info = {
                    'title': chosen['title'],
                    'thumbnail': chosen.get('thumbnail', ''),
                    'entries': [chosen.get('raw_entry', {})],
                    '_type': 'video'
                }
                self.update_video_info_ui(self.youtube_info)
        else:
            self.preview_frame.setText("Busca cancelada.")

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
            self.settings_dir_input.setText(dir_path)
            self._save_settings()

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

    # ─────────────────────────────────────────────────────────────────────────
    # DownloadManager: Slots thread-safe
    # ─────────────────────────────────────────────────────────────────────────

    def _on_task_started(self, task_id: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_status("Baixando...")

    def _on_task_progress(self, task_id: str, downloaded: float, total: float, speed: float, eta: float, stage: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.update_metrics(downloaded, total, speed, eta, stage)

    def _on_task_status(self, task_id: str, status_msg: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_status(status_msg)

    def _on_task_finished(self, task_id: str, file_path: str, metadata: dict):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_finished(file_path, metadata)
            widget.open_folder_signal.connect(open_file_folder)

        # Salva no histórico
        if metadata:
            storage.save_history_entry(
                title=metadata.get("title", "Sem título"),
                formato=metadata.get("formato", ""),
                qualidade=metadata.get("qualidade", ""),
                file_path=file_path,
                thumbnail_url=metadata.get("thumbnail_url", ""),
                url=metadata.get("url", ""),
                source=metadata.get("source", "YouTube"),
                history_lock=self.history_lock,
                status="Concluído",
                artist=metadata.get("artist", ""),
                album=metadata.get("album", "")
            )

        # Notificação no sistema via bandeja
        if self.tray_icon and metadata:
            track_title = metadata.get("title", "Download concluído")
            self.tray_icon.showMessage(
                "Download Concluído",
                f"{track_title[:45]}",
                QSystemTrayIcon.Information,
                3000
            )

        # Atualiza botões se não há mais downloads ativos
        if not self.download_manager.has_active_tasks():
            self.cancel_btn.setEnabled(False)
            self.download_btn.setEnabled(True)

    def _on_task_error(self, task_id: str, error_msg: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_error(error_msg)
        logger.error(f"[UI] Erro na tarefa {task_id}: {error_msg}")

        if not self.download_manager.has_active_tasks():
            self.cancel_btn.setEnabled(False)
            self.download_btn.setEnabled(True)

    def _on_task_cancelled(self, task_id: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_status("Cancelado")

        if not self.download_manager.has_active_tasks():
            self.cancel_btn.setEnabled(False)
            self.download_btn.setEnabled(True)

    def _create_download_widget(self, task: DownloadTask, title: str, thumbnail_url: str = "") -> DownloadItemWidget:
        """Cria e registra um DownloadItemWidget para uma DownloadTask."""
        source = task.source
        widget = DownloadItemWidget(title, task_id=task.task_id, status="Na fila", source=source)
        widget.url = task.url
        widget.thumbnail_url = thumbnail_url
        widget.format_pref = task.formato
        widget.add_to_favorites_signal.connect(self._save_favorite)
        widget.cancel_requested.connect(self.download_manager.cancel_task)
        widget.open_folder_signal.connect(open_file_folder)
        self.task_widgets[task.task_id] = widget
        self.downloads_container_layout.addWidget(widget)
        return widget

    # ─────────────────────────────────────────────────────────────────────────
    # start_download: usa DownloadManager
    # ─────────────────────────────────────────────────────────────────────────

    def start_download(self):
        url = getattr(self, 'current_verified_url', '') or self.url_input.text().strip()
        if not url and not self.spotify_songs:
            return

        formato = self.format_combo.currentText()
        qualidade = self.quality_combo.currentText()

        # ─── Spotify: Música / Álbum / Playlist ───────────────────────────────
        if self.is_spotify_url and self.spotify_songs:
            if len(self.spotify_songs) == 1:
                song = self.spotify_songs[0]
                title = f"{song.artist} - {song.name}"
                task = DownloadTask(
                    url=song.url,
                    title=title,
                    source="Spotify",
                    formato=formato,
                    qualidade=qualidade,
                    download_directory=self.download_directory,
                    spotify_songs=self.spotify_songs,
                    thumbnail_url=getattr(song, 'cover_url', ''),
                    artist=getattr(song, 'artist', ''),
                    album=getattr(song, 'album_name', ''),
                )
                self._create_download_widget(task, title, task.thumbnail_url)
                self.cancel_btn.setEnabled(True)
                self.download_btn.setEnabled(False)
                self.download_manager.submit_task(task)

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

                    dl_title = f"Spotify ({len(selected_songs)} faixa{'s' if len(selected_songs) != 1 else ''})"
                    task = DownloadTask(
                        url=selected_songs[0].url if len(selected_songs) == 1 else url,
                        title=dl_title,
                        source="Spotify",
                        formato=formato,
                        qualidade=qualidade,
                        download_directory=self.download_directory,
                        spotify_songs=selected_songs,
                        total_tracks=len(selected_songs),
                        thumbnail_url=thumb_url,
                    )
                    self._create_download_widget(task, dl_title, thumb_url)
                    self.cancel_btn.setEnabled(True)
                    self.download_btn.setEnabled(False)
                    self.download_manager.submit_task(task)

        # ─── YouTube / yt-dlp ─────────────────────────────────────────────────
        else:
            yt_info = getattr(self, 'youtube_info', {})
            entries = [e for e in (yt_info.get('entries') or []) if e is not None]
            is_playlist = yt_info.get('_type') in ('playlist', 'multi_video') or len(entries) > 1

            if is_playlist and entries:
                tracks = []
                for i, entry in enumerate(entries):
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
                        'track_number': i + 1,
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

                    # Padding correto: usa tamanho total da playlist
                    max_track_num = len(entries)

                    self.cancel_btn.setEnabled(True)
                    self.download_btn.setEnabled(False)

                    for track in selected:
                        track_url = track.get('url', '')
                        if not track_url:
                            continue
                        task = DownloadTask(
                            url=track_url,
                            title=track['title'],
                            source="YouTube",
                            formato=formato,
                            qualidade=qualidade,
                            download_directory=self.download_directory,
                            track_number=track.get('track_number'),
                            total_tracks=max_track_num,
                            thumbnail_url=track.get('thumbnail', ''),
                        )
                        self._create_download_widget(task, track['title'], task.thumbnail_url)
                        self.download_manager.submit_task(task)

            else:
                # Vídeo / áudio único do YouTube
                yt_title = yt_info.get('title', 'Aguardando...') if yt_info else 'Aguardando...'
                yt_thumb = yt_info.get('thumbnail', '') if yt_info else ''
                task = DownloadTask(
                    url=url,
                    title=yt_title,
                    source="YouTube",
                    formato=formato,
                    qualidade=qualidade,
                    download_directory=self.download_directory,
                    thumbnail_url=yt_thumb,
                )
                self._create_download_widget(task, yt_title, yt_thumb)
                self.cancel_btn.setEnabled(True)
                self.download_btn.setEnabled(False)
                self.download_manager.submit_task(task)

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
        """Cancela todos os downloads ativos."""
        self.download_manager.cancel_all()
        self.cancel_btn.setEnabled(False)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        text = ""
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                u_str = u.toString().strip()
                if u_str.startswith("http://") or u_str.startswith("https://"):
                    text = u_str
                    break
        if not text and event.mimeData().hasText():
            text = event.mimeData().text().strip()

        if text:
            event.acceptProposedAction()
            self.switch_tab(0)
            self.url_input.setText(text)
            self.check_url()
        else:
            event.ignore()

    def setup_tray_icon(self):
        """Inicializa o ícone da bandeja do sistema com menu de contexto."""
        icon_path = get_resource_path(os.path.join("assets", "icon.png"))
        if not os.path.exists(icon_path):
            icon_path = get_resource_path(os.path.join("assets", "icon.ico"))
        self.app_icon = QIcon(icon_path)
        self.setWindowIcon(self.app_icon)

        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = QSystemTrayIcon(self.app_icon, self)
            self.tray_icon.setToolTip("Offstream Pro")

            tray_menu = QMenu()
            open_action = QAction("Abrir Offstream", self)
            open_action.triggered.connect(self._restore_from_tray)
            tray_menu.addAction(open_action)

            tray_menu.addSeparator()

            quit_action = QAction("Sair do Offstream", self)
            quit_action.triggered.connect(self._force_quit)
            tray_menu.addAction(quit_action)

            self.tray_icon.setContextMenu(tray_menu)
            self.tray_icon.activated.connect(self._on_tray_activated)
            self.tray_icon.show()
        else:
            self.tray_icon = None

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._restore_from_tray()

    def _restore_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _force_quit(self):
        self._is_force_quitting = True
        if self.tray_icon:
            self.tray_icon.hide()
        if self.download_manager.has_active_tasks():
            self.download_manager.shutdown(cancel_pending=True)
        QApplication.quit()

    def _on_create_shortcut_clicked(self):
        ok, msg = create_desktop_shortcut()
        if ok:
            self.create_shortcut_btn.setText("✔  Atalho Criado com Sucesso!")
            QTimer.singleShot(3000, lambda: self.create_shortcut_btn.setText("🖥️  Criar Atalho na Área de Trabalho"))
        else:
            self.create_shortcut_btn.setText(f"⚠️  {msg[:30]}")
            QTimer.singleShot(4000, lambda: self.create_shortcut_btn.setText("🖥️  Criar Atalho na Área de Trabalho"))

    def closeEvent(self, event):
        """Se houver downloads ativos, minimiza para a bandeja com aviso; senão encerra."""
        if getattr(self, '_is_force_quitting', False):
            if self.tray_icon:
                self.tray_icon.hide()
            self.download_manager.shutdown(cancel_pending=True)
            event.accept()
            return

        if self.download_manager.has_active_tasks():
            event.ignore()
            self.hide()
            if self.tray_icon:
                self.tray_icon.showMessage(
                    "Offstream Pro",
                    "Os downloads continuam em execução em segundo plano.",
                    QSystemTrayIcon.Information,
                    3000
                )
        else:
            if self.tray_icon:
                self.tray_icon.hide()
            self.download_manager.shutdown(cancel_pending=True)
            event.accept()


if __name__ == "__main__":
    # Define AppUserModelID no Windows para agrupar corretamente o ícone na barra de tarefas
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Offstream.Pro.MediaDownloader")
    except Exception:
        pass

    app = QApplication(sys.argv)

    # Garante instância única via QLockFile
    lock_path = os.path.join(storage.get_app_data_dir(), "offstream.lock")
    lock_file = QLockFile(lock_path)
    lock_file.setStaleLockTime(30000)
    if not lock_file.tryLock(100):
        logger.warning("[Offstream] Outra instância do aplicativo já está em execução.")
        sys.exit(0)

    window = MediaDownloaderPro()
    window._lock_file = lock_file
    window.show()
    sys.exit(app.exec())

