from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QFrame, QComboBox,
                               QScrollArea)
from PySide6.QtCore import Qt


class HomePage(QWidget):
    """Página Inicial do Offstream Pro: Busca, Preview, Configurações de Formato e Downloads Ativos."""

    def __init__(self, download_directory="", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        # Barra de URL / Busca
        search_frame = QFrame()
        search_frame.setObjectName("search_frame")
        search_frame.setFixedHeight(60)
        search_layout = QHBoxLayout(search_frame)
        search_layout.setContentsMargins(10, 5, 10, 5)

        self.url_input = QLineEdit()
        self.url_input.setObjectName("url_input")
        self.url_input.setPlaceholderText("Cole o link ou digite o nome para buscar...")

        self.verify_btn = QPushButton("Verificar / Buscar")
        self.verify_btn.setObjectName("verify_btn")
        self.verify_btn.setCursor(Qt.PointingHandCursor)

        search_layout.addWidget(self.url_input)
        search_layout.addWidget(self.verify_btn)
        layout.addWidget(search_frame)

        # Grade Principal (Preview + Controles)
        content_grid_frame = QFrame()
        content_grid_frame.setObjectName("content_grid_frame")
        grid_layout = QHBoxLayout(content_grid_frame)
        grid_layout.setContentsMargins(20, 20, 20, 20)
        grid_layout.setSpacing(30)

        # Lado Esquerdo: Preview e Capa Manual
        left_layout = QVBoxLayout()
        left_layout.setSpacing(12)

        self.preview_frame = QLabel("Preview")
        self.preview_frame.setObjectName("preview_frame")
        self.preview_frame.setAlignment(Qt.AlignCenter)
        self.preview_frame.setFixedSize(320, 180)
        left_layout.addWidget(self.preview_frame)

        # Painel de Capa Manual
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

        self.btn_download_cover_only = QPushButton("💾 Baixar Capa")
        self.btn_download_cover_only.setObjectName("btn_download_cover_only")
        self.btn_download_cover_only.setFixedHeight(28)
        self.btn_download_cover_only.setCursor(Qt.PointingHandCursor)

        self.btn_copy_cover_link = QPushButton("📋 Copiar Link")
        self.btn_copy_cover_link.setObjectName("btn_copy_cover_link")
        self.btn_copy_cover_link.setFixedHeight(28)
        self.btn_copy_cover_link.setCursor(Qt.PointingHandCursor)

        cover_actions_layout.addWidget(self.btn_load_manual_cover)
        cover_actions_layout.addWidget(self.btn_download_cover_only)
        cover_actions_layout.addWidget(self.btn_copy_cover_link)
        manual_cover_layout.addLayout(cover_actions_layout)

        left_layout.addWidget(self.manual_cover_panel)
        self.manual_cover_panel.setVisible(False)
        grid_layout.addLayout(left_layout)

        # Lado Direito: Controles
        controls_layout = QVBoxLayout()
        controls_layout.setSpacing(15)

        # Formato e Qualidade
        fq_layout = QHBoxLayout()
        self.format_combo = QComboBox()
        self.format_combo.setObjectName("format_combo")
        self.format_combo.addItems(["MP4", "WEBM", "Opus (Melhor)", "AAC 256k", "MP3", "WAV"])

        self.quality_combo = QComboBox()
        self.quality_combo.setObjectName("quality_combo")

        fq_lbl = QLabel("Formato")
        fq_lbl.setStyleSheet("color: #a0a0a0;")
        fq_layout.addWidget(fq_lbl)
        fq_layout.addWidget(self.format_combo)
        fq_layout.addWidget(QLabel("Qualidade"))
        fq_layout.addWidget(self.quality_combo)
        controls_layout.addLayout(fq_layout)

        # Diretório
        dir_layout = QHBoxLayout()
        self.dir_input = QLineEdit(download_directory)
        self.dir_input.setObjectName("dir_input")
        self.dir_input.setReadOnly(True)
        self.dir_btn = QPushButton("📂")
        self.dir_btn.setObjectName("dir_btn")
        self.dir_btn.setFixedSize(35, 35)
        dir_layout.addWidget(self.dir_input)
        dir_layout.addWidget(self.dir_btn)
        controls_layout.addWidget(QLabel("Diretório de Download"))
        controls_layout.addLayout(dir_layout)

        # Botões de Ação
        action_layout = QHBoxLayout()
        action_layout.setAlignment(Qt.AlignCenter)
        action_layout.setSpacing(20)

        self.download_btn = QPushButton("⬇️ Download")
        self.download_btn.setObjectName("download_btn")
        self.download_btn.setFixedHeight(45)
        self.download_btn.setFixedWidth(140)
        self.download_btn.setEnabled(False)

        self.cancel_btn = QPushButton("⏹️ Cancelar")
        self.cancel_btn.setObjectName("cancel_btn")
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setEnabled(False)

        action_layout.addWidget(self.download_btn)
        action_layout.addWidget(self.cancel_btn)

        controls_layout.addStretch()
        controls_layout.addLayout(action_layout)

        grid_layout.addLayout(controls_layout)
        layout.addWidget(content_grid_frame)

        # Seção de Downloads Ativos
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
