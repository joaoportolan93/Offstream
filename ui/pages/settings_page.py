from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QFrame, QSlider)
from PySide6.QtCore import Qt


class SettingsPage(QWidget):
    """Página de Configurações Gerais e Integração Windows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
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

        # Diretório de download
        dir_label = QLabel("Diretório de Download:")
        dir_layout = QHBoxLayout()
        self.settings_dir_input = QLineEdit()
        self.settings_dir_input.setReadOnly(True)
        self.settings_dir_btn = QPushButton("Escolher")
        self.settings_dir_btn.setObjectName("choose_dir_settings_btn")
        self.settings_dir_btn.setCursor(Qt.PointingHandCursor)
        dir_layout.addWidget(self.settings_dir_input)
        dir_layout.addWidget(self.settings_dir_btn)

        s_layout.addWidget(dir_label)
        s_layout.addLayout(dir_layout)

        # Downloads simultâneos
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

        # Atalho na Área de Trabalho
        shortcut_label = QLabel("Integração com o Windows:")
        shortcut_layout = QHBoxLayout()
        self.create_shortcut_btn = QPushButton("🖥️  Criar Atalho na Área de Trabalho")
        self.create_shortcut_btn.setFixedHeight(38)
        self.create_shortcut_btn.setCursor(Qt.PointingHandCursor)
        shortcut_layout.addWidget(self.create_shortcut_btn)
        s_layout.addWidget(shortcut_label)
        s_layout.addLayout(shortcut_layout)

        # Botão Salvar
        self.settings_save_btn = QPushButton("Salvar Configurações")
        self.settings_save_btn.setObjectName("save_settings_btn")
        self.settings_save_btn.setFixedHeight(40)
        self.settings_save_btn.setCursor(Qt.PointingHandCursor)
        s_layout.addWidget(self.settings_save_btn)

        layout.addWidget(setting_frame)
        layout.addStretch()
