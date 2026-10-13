import threading
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QFrame, QScrollArea, QCheckBox,
                               QRadioButton, QButtonGroup, QWidget)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QImage, QPainter, QPainterPath

from utils import _fetch_image_bytes


class TrackSelectorDialog(QDialog):
    update_cover_signal = Signal(QImage)

    def __init__(self, title, tracks, thumbnail_url=None, single_select=False, parent=None):
        """
        tracks: lista de dicts com {'title': str, 'url': str (opcional), 'artist': str (opcional), 'duration': str (opcional), 'thumbnail': str (opcional)}
        single_select: se True, opera em modo de seleção única com radio buttons (para resultados de busca)
        """
        super().__init__(parent)
        self.update_cover_signal.connect(self._apply_cover_from_image)
        self.single_select = single_select
        self.setWindowTitle("Resultados da Busca" if single_select else "Selecionar Faixas")
        self.setMinimumSize(600, 680)
        self.setMaximumSize(700, 800)
        self.setModal(True)
        self.tracks = tracks
        self.thumbnail_url = thumbnail_url
        self.selected_tracks = []
        self.download_all = False
        self.save_cover = False
        self.radio_buttons = []
        self.radio_group = None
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
            QRadioButton {
                color: #c0c0d0;
                font-size: 13px;
                spacing: 8px;
            }
            QRadioButton::indicator {
                width: 18px;
                height: 18px;
                border-radius: 9px;
                border: 2px solid #454555;
                background: #252535;
            }
            QRadioButton::indicator:checked {
                background-color: #4a90e2;
                border: 2px solid #4a90e2;
            }
            QRadioButton::indicator:hover {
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

        count_text = (
            f"{len(self.tracks)} resultado{'s' if len(self.tracks) != 1 else ''}"
            if self.single_select else
            f"{len(self.tracks)} faixa{'s' if len(self.tracks) != 1 else ''}"
        )
        count_label = QLabel(count_text)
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
        if self.single_select:
            self.cover_check.setVisible(False)
            if not thumbnail_url:
                self.cover_label.setText("🔍\nBusca")
        info_layout.addWidget(self.cover_check)
        header_layout.addLayout(info_layout)
        root_layout.addWidget(header)

        # --- Controles da lista ---
        controls_bar = QFrame()
        controls_bar.setFixedHeight(48)
        controls_bar.setStyleSheet("background-color: #1a1a2a; border-bottom: 1px solid #252535;")
        controls_layout = QHBoxLayout(controls_bar)
        controls_layout.setContentsMargins(20, 0, 20, 0)

        sel_text = "Resultados da Busca (duplo clique para escolher):" if self.single_select else "Faixas"
        sel_label = QLabel(sel_text)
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

        if self.single_select:
            sel_all_btn.setVisible(False)
            desel_all_btn.setVisible(False)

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
        self.radio_buttons = []
        if self.single_select:
            self.radio_group = QButtonGroup(self)

        total_tracks = len(self.tracks)
        digits = max(len(str(total_tracks)), 2)
        for i, track in enumerate(self.tracks):
            # Guarda o número original da faixa no álbum no dict (1-based)
            track['track_number'] = i + 1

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

            # Número da faixa (formatado com zeros à esquerda)
            num_label = QLabel(str(i + 1).zfill(digits))
            num_label.setFixedWidth(28)
            num_label.setStyleSheet("color: #505060; font-size: 12px; background: transparent;")
            num_label.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(num_label)

            track_title = track.get('title', f'Faixa {i+1}')
            artist = track.get('artist', '')
            display_text = f"{track_title}" + (f" — {artist}" if artist else "")

            if self.single_select:
                rb = QRadioButton(display_text)
                if i == 0:
                    rb.setChecked(True)
                self.radio_group.addButton(rb, i)
                rb.toggled.connect(lambda checked, t=track: self._on_radio_toggled(checked, t))
                row_layout.addWidget(rb, 1)
                self.radio_buttons.append((rb, track))

                # Permite clicar em qualquer lugar da linha ou dar duplo clique para escolher
                row.mousePressEvent = lambda event, r=rb: r.setChecked(True)
                row.mouseDoubleClickEvent = lambda event, r=rb: (r.setChecked(True), self._on_download_selected())
            else:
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
                self.checkboxes.append((cb, track))

            # Duração (se disponível)
            duration = track.get('duration', '')
            if duration:
                dur_label = QLabel(duration)
                dur_label.setStyleSheet("color: #505060; font-size: 12px; background: transparent;")
                dur_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                row_layout.addWidget(dur_label)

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

        sel_btn_text = "✔  Escolher Faixa" if self.single_select else "⬇️  Baixar Selecionadas"
        sel_btn = QPushButton(sel_btn_text)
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
        if self.single_select:
            all_btn.setVisible(False)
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
            self.update_cover_signal.emit(image)
        except Exception as e:
            print(f"[TrackSelector] Erro ao carregar capa: {e}")

    def _apply_cover_from_image(self, image):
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

    def _on_radio_toggled(self, checked, track):
        if checked:
            thumb = track.get('thumbnail')
            if thumb:
                threading.Thread(target=self._load_cover, args=(thumb,), daemon=True).start()

    def _on_download_selected(self):
        if self.single_select:
            selected = [t for rb, t in self.radio_buttons if rb.isChecked()]
            if not selected and self.radio_buttons:
                selected = [self.radio_buttons[0][1]]
            self.selected_tracks = selected
            self.accept()
            return

        self.download_all = False
        self.save_cover = self.cover_check.isChecked()
        self.selected_tracks = [track for cb, track in self.checkboxes if cb.isChecked()]
        if not self.selected_tracks:
            return
        self.accept()
