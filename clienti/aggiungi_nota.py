# aggiungi_nota.py
"""Dialogo per aggiungere o modificare la nota scritta di un cliente in una data precisa.

Cambiando data nel selettore si vede e si salva solo il testo di quel giorno.
"""

from core import style
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QLabel,
    QPushButton,
    QTextEdit,
    QHBoxLayout,
    QVBoxLayout,
)

class AggiungiNotaDialog(QDialog):
    """Finestra modale con il testo della nota di una data.

    Al salvataggio riempie `testo_inserito`. `allegato_finale` resta None:
    la nota è solo testo e i file già presenti non vengono toccati."""

    def __init__(self, nome_cliente, parent=None, nota_iniziale="",
                 date_opzioni=None, data_default=None, allegati_per_data=None,
                 note_per_data=None):
        super().__init__(parent)
        # Finestra modale: blocca gli elementi sottostanti e mantiene la
        # selezione del cliente nella Cartella Cliente.
        self.setWindowModality(Qt.ApplicationModal)
        self.setModal(True)
        self.nome_cliente = nome_cliente
        self.nota_iniziale = nota_iniziale or ""
        # note_per_data: {data_iso: testo della nota GIÀ salvata per quel giorno}.
        # Passando il testo corretto a seconda del giorno scelto, ogni data ha la
        # SUA nota (oggi, da fare, passata) e cambiando giorno il campo si aggiorna.
        self.note_per_data = dict(note_per_data or {})
        self.testo_inserito = ""
        # date_opzioni: lista di date ISO (AAAA-MM-GG) tra cui scegliere
        # (per es. oggi + appuntamenti futuri). Se vuota, nessun selettore.
        self.date_opzioni = list(date_opzioni or [])
        self.data_default = data_default or (self.date_opzioni[0] if self.date_opzioni else None)
        self.data_selezionata_iso = self.data_default
        self.allegato_finale = None
        self.init_ui()

    def init_ui(self):
        """Costruisce il selettore data, il campo nota e i pulsanti."""
        titolo_finestra = "Modifica Nota" if self.nota_iniziale else "Aggiungi Nota"
        self.setWindowTitle(titolo_finestra)
        self.resize(560, 460)
        self.setMinimumSize(480, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Intestazione con il nome del cliente
        if self.nota_iniziale:
            lbl_titolo = QLabel(f"Modifica la nota per <b>{self.nome_cliente}</b>:")
        else:
            lbl_titolo = QLabel(f"Inserisci la nota per <b>{self.nome_cliente}</b>:")
        if hasattr(style, "FONT_INPUT"):
            lbl_titolo.setFont(style.FONT_INPUT)
        layout.addWidget(lbl_titolo)

        # Selettore della data (oggi o prossimi appuntamenti)
        if self.date_opzioni:
            riga_data = QHBoxLayout()
            lbl_data = QLabel("📅 Data:")
            if hasattr(style, "FONT_INPUT"):
                lbl_data.setFont(style.FONT_INPUT)
            riga_data.addWidget(lbl_data)

            self.combo_data = QComboBox()
            if hasattr(style, "FONT_INPUT"):
                self.combo_data.setFont(style.FONT_INPUT)
            self.combo_data.setMaxVisibleItems(8)

            oggi_iso = QDate.currentDate().toString("yyyy-MM-dd")
            for data_iso in self.date_opzioni:
                if data_iso == oggi_iso:
                    etichetta = "Oggi (appuntamento in corso)"
                else:
                    try:
                        qd = QDate.fromString(data_iso, "yyyy-MM-dd")
                        if data_iso < oggi_iso:
                            etichetta = qd.toString("dd-MM-yyyy") + " (appuntamento passato)"
                        else:
                            etichetta = qd.toString("dd-MM-yyyy") + " (appuntamento futuro)"
                    except Exception:
                        etichetta = data_iso
                self.combo_data.addItem(etichetta, userData=data_iso)

            if self.data_default is not None:
                idx = self.combo_data.findData(self.data_default)
                if idx >= 0:
                    self.combo_data.setCurrentIndex(idx)
            self.combo_data.currentIndexChanged.connect(self._data_cambiata)
            riga_data.addWidget(self.combo_data, 1)
            layout.addLayout(riga_data)

        # Casella di testo multilinea per la nota
        self.txt_nota = QTextEdit()
        if hasattr(style, "FONT_INPUT"):
            self.txt_nota.setFont(style.FONT_INPUT)
        self.txt_nota.setMinimumHeight(240)
        self.txt_nota.setPlaceholderText("Scrivi qui la nota...")
        # Precarica la nota della data inizialmente selezionata (se la data ha
        # già la sua nota, quella vince; altrimenti si usa nota_iniziale).
        if self.data_default in self.note_per_data:
            self.txt_nota.setPlainText(self.note_per_data.get(self.data_default) or "")
        elif self.nota_iniziale:
            self.txt_nota.setPlainText(self.nota_iniziale)
        self._cursore_in_fondo()
        layout.addWidget(self.txt_nota)
        from interfaccia.widgets_utili import abilita_auto_puntini
        abilita_auto_puntini(self.txt_nota)

        # Pulsanti Annulla / Salva
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_annulla = QPushButton("Annulla")
        if hasattr(style, "STYLE_BTN_ANNULLA"):
            btn_annulla.setStyleSheet(
                style.STYLE_BTN_ANNULLA + "\n    QPushButton { font-size: 14pt; }"
            )
        if hasattr(style, "FONT_BUTTON"):
            btn_annulla.setFont(style.FONT_BUTTON)
        btn_annulla.setMinimumHeight(52)
        btn_annulla.setMinimumWidth(140)
        btn_annulla.clicked.connect(self.reject)
        btn_layout.addWidget(btn_annulla)

        btn_salva = QPushButton("Salva")
        btn_salva.setDefault(True)
        if hasattr(style, "STYLE_BTN_SALVA"):
            btn_salva.setStyleSheet(
                style.STYLE_BTN_SALVA + "\n    QPushButton { font-size: 14pt; }"
            )
        if hasattr(style, "FONT_BUTTON"):
            btn_salva.setFont(style.FONT_BUTTON)
        btn_salva.setMinimumHeight(52)
        btn_salva.setMinimumWidth(140)
        btn_salva.clicked.connect(self.conferma_nota)
        btn_layout.addWidget(btn_salva)

        layout.addLayout(btn_layout)

    def _data_cambiata(self, index):
        data_iso = self.combo_data.itemData(index)
        if data_iso:
            self.data_selezionata_iso = data_iso
            self.txt_nota.setPlainText(self.note_per_data.get(data_iso) or "")
            self._cursore_in_fondo()

    def _cursore_in_fondo(self):
        """Le note già salvate restano sopra. La nuova si scrive sotto."""
        cursore = self.txt_nota.textCursor()
        cursore.movePosition(QTextCursor.MoveOperation.End)
        self.txt_nota.setTextCursor(cursore)

    def conferma_nota(self):
        from interfaccia.widgets_utili import normalizza_nota, testo_campo_nota_semplice
        self.testo_inserito = normalizza_nota(testo_campo_nota_semplice(self.txt_nota))
        self.allegato_finale = None
        self.accept()