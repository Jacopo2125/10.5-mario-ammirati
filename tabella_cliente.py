# tabella_cliente.py
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QTabWidget, QVBoxLayout

import style
from tabella_operatore import TabellaSingoloOperatoreWidget

class TabellaClienteWidget(QFrame):
    """Widget principale che raccoglie i tab distinti per Mario e Daniela."""

    richiedi_aggiornamento = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        self.tabs = QTabWidget()
        if hasattr(style, "FONT_FORM"):
            self.tabs.setFont(style.FONT_FORM)

        self.tab_mario = TabellaSingoloOperatoreWidget("Mario", parent=self)
        self.tab_daniela = TabellaSingoloOperatoreWidget("Daniela", parent=self)

        # Propaga i segnali dei singoli tab verso l'esterno
        self.tab_mario.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)
        self.tab_daniela.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)

        self.tabs.addTab(self.tab_mario, "✂️ Mario")
        self.tabs.addTab(self.tab_daniela, "💇‍♀️ Daniela")

        main_layout.addWidget(self.tabs)

    def imposta_dati(self, appuntamenti):
        self.tab_mario.imposta_dati(appuntamenti)
        self.tab_daniela.imposta_dati(appuntamenti)