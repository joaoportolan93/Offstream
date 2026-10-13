from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QListWidget


class FavoritesPage(QWidget):
    """Página de Músicas e Vídeos Favoritos."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)

        title = QLabel("Favoritos")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: white; margin-bottom: 20px;")
        layout.addWidget(title)

        self.favorites_list = QListWidget()
        self.favorites_list.setObjectName("favorites_list")
        layout.addWidget(self.favorites_list)
