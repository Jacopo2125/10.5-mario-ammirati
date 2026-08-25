# aggiungi_nota.py

import style
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QHBoxLayout,
    QPushButton,
)

class AggiungiNotaDialog(QDialog):
    def __init__(self, nome_cliente, parent=None):
        super().__init__(parent)
        self.nome_cliente = nome_cliente
        self.testo_inserito = ""
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Aggiungi Nota")
        self.resize(400, 250)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Intestazione con il nome del cliente
        lbl_titolo = QLabel(f"Inserisci la nota per <b>{self.nome_cliente}</b>:")
        if hasattr(style, "FONT_INPUT"):
            lbl_titolo.setFont(style.FONT_INPUT)
        layout.addWidget(lbl_titolo)

        # Casella di testo multilinea per la nota
        self.txt_nota = QTextEdit()
        if hasattr(style, "FONT_INPUT"):
            self.txt_nota.setFont(style.FONT_INPUT)
        self.txt_nota.setPlaceholderText("Scrivi qui la nota dell'appuntamento...")
        layout.addWidget(self.txt_nota)

        # Pulsanti Annulla / Salva
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_annulla = QPushButton("Annulla")
        if hasattr(style, "STYLE_BTN_ANNULLA"):
            btn_annulla.setStyleSheet(style.STYLE_BTN_ANNULLA)
        btn_annulla.clicked.connect(self.reject)
        btn_layout.addWidget(btn_annulla)

        btn_salva = QPushButton("Salva")
        btn_salva.setDefault(True)
        if hasattr(style, "STYLE_BTN_SALVA"):
            btn_salva.setStyleSheet(style.STYLE_BTN_SALVA)
        btn_salva.clicked.connect(self.conferma_nota)
        btn_layout.addWidget(btn_salva)

        layout.addLayout(btn_layout)

    def conferma_nota(self):
        testo = self.txt_nota.toPlainText().strip()
        if testo:
            self.testo_inserito = testo
            self.accept()
        else:
            self.txt_nota.setFocus()