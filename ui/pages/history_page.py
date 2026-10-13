from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QListWidget, QPushButton
from PySide6.QtCore import Qt


class HistoryPage(QWidget):
    """Página de Histórico de Downloads."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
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
