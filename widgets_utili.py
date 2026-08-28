from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QFrame

class SettimanaWidget(QFrame):
    """Widget per gestire lo scroll della rotellina mouse sulla barra della settimana."""

    def __init__(self, parent_tabella=None):
        super().__init__()
        self.parent_tabella = parent_tabella

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta > 0:
            self.parent_tabella.settimana_precedente()
        elif delta < 0:
            self.parent_tabella.settimana_successiva()
        event.accept()