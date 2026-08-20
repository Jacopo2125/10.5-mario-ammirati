import style
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import db


class TuttiPazientiWidget(QFrame):
    # Segnale emesso quando un appuntamento viene eliminato
    richiedi_aggiornamento = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tutti_appuntamenti = []
        self.init_ui()

    def init_ui(self):
        layout_principale = QVBoxLayout()
        self.setLayout(layout_principale)

        # --- 1. TITOLO IN ALTO ---
        lbl_titolo = QLabel("Tutti gli Appuntamenti")
        if hasattr(style, "FONT_TITLE"):
            lbl_titolo.setFont(style.FONT_TITLE)
        layout_principale.addWidget(lbl_titolo)

        # --- 2. BARRA DI RICERCA E FILTRI (SOTTO IL TITOLO) ---
        filter_bar_layout = QHBoxLayout()

        # A SINISTRA: Barra di ricerca universale
        search_label = QLabel("🔍 Cerca:")
        if hasattr(style, "FONT_INPUT"):
            search_label.setFont(style.FONT_INPUT)
        filter_bar_layout.addWidget(search_label)

        self.input_ricerca = QLineEdit()
        self.input_ricerca.setPlaceholderText(
            "Cerca per nome paziente, telefono, note..."
        )
        self.input_ricerca.setClearButtonEnabled(True)
        if hasattr(style, "FONT_INPUT"):
            self.input_ricerca.setFont(style.FONT_INPUT)
        self.input_ricerca.textChanged.connect(self.filtra_appuntamenti)
        filter_bar_layout.addWidget(self.input_ricerca)

        # Spaziatore tra ricerca e filtri data
        filter_bar_layout.addSpacing(20)

        # A DESTRA: Filtri Mese ed Anno
        lbl_mese = QLabel("Mese:")
        if hasattr(style, "FONT_INPUT"):
            lbl_mese.setFont(style.FONT_INPUT)
        filter_bar_layout.addWidget(lbl_mese)

        self.combo_mese = QComboBox()
        if hasattr(style, "FONT_INPUT"):
            self.combo_mese.setFont(style.FONT_INPUT)
        self.combo_mese.addItem("Tutti i mesi", None)
        mesi = [
            ("Gennaio", "01"), ("Febbraio", "02"), ("Marzo", "03"),
            ("Aprile", "04"), ("Maggio", "05"), ("Giugno", "06"),
            ("Luglio", "07"), ("Agosto", "08"), ("Settembre", "09"),
            ("Ottobre", "10"), ("Novembre", "11"), ("Dicembre", "12")
        ]
        for nome_mese, val in mesi:
            self.combo_mese.addItem(nome_mese, val)
        self.combo_mese.currentIndexChanged.connect(self.filtra_appuntamenti)
        filter_bar_layout.addWidget(self.combo_mese)

        lbl_anno = QLabel("Anno:")
        if hasattr(style, "FONT_INPUT"):
            lbl_anno.setFont(style.FONT_INPUT)
        filter_bar_layout.addWidget(lbl_anno)

        self.combo_anno = QComboBox()
        if hasattr(style, "FONT_INPUT"):
            self.combo_anno.setFont(style.FONT_INPUT)
        self.combo_anno.addItem("Tutti gli anni", None)
        
        # Popola gli anni dal corrente a ritroso fino al 1990
        anno_corrente = QDate.currentDate().year()
        for anno in range(anno_corrente, 1989, -1):
            self.combo_anno.addItem(str(anno), str(anno))
        self.combo_anno.currentIndexChanged.connect(self.filtra_appuntamenti)
        filter_bar_layout.addWidget(self.combo_anno)

        layout_principale.addLayout(filter_bar_layout)

        # --- 3. TABELLA APPUNTAMENTI (6 Colonne: Data, Ora, Paziente, Telefono, Note, Prezzo) ---
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Data", "Ora", "Paziente", "Telefono", "Note", "Prezzo"]
        )
        
        if hasattr(style, "TABELLA_STYLE"):
            self.table.setStyleSheet(style.TABELLA_STYLE)
        # Font intestazioni
        if hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)

        layout_principale.addWidget(self.table)

        # --- 4. AZIONI (PULSANTE ELIMINA) ---
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_elimina = QPushButton("🗑️ Elimina Selezionato")
        if hasattr(style, "BTN_ELIMINA_STYLE"):
            btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        btn_elimina.clicked.connect(self.elimina_appuntamento)

        btn_layout.addWidget(btn_elimina)
        layout_principale.addLayout(btn_layout)

    def imposta_dati(self, appuntamenti):
        """
        Riceve gli appuntamenti, li ordina dal più recente al meno recente
        e aggiorna la visualizzazione.
        """
        self.tutti_appuntamenti = sorted(
            appuntamenti,
            key=lambda x: (
                str(x.get("data_appuntamento", "")),
                str(x.get("ora_appuntamento", "")),
            ),
            reverse=True,
        )
        self.filtra_appuntamenti()

    def aggiorna_tabella(self, dati):
        """Popola le righe della QTableWidget gestendo anche la colonna Prezzo (dal db 'prezzi')."""
        self.table.setRowCount(0)

        for row_idx, app in enumerate(dati):
            self.table.insertRow(row_idx)

            # --- Formattazione Data (dd-MM-yyyy) ---
            data_raw = str(app.get("data_appuntamento", ""))
            qdate = QDate.fromString(data_raw, "yyyy-MM-dd")
            data_formattata = (
                qdate.toString("dd-MM-yyyy") if qdate.isValid() else data_raw
            )

            item_data = QTableWidgetItem(data_formattata)
            item_data.setData(Qt.UserRole, app.get("id"))
            item_data.setFlags(item_data.flags() ^ Qt.ItemIsEditable)

            if hasattr(style, "FONT_INPUT"):
                item_data.setFont(style.FONT_INPUT)

            self.table.setItem(row_idx, 0, item_data)

            # --- Formattazione Ora (hh:mm) ---
            ora_raw = str(app.get("ora_appuntamento", ""))
            ora_parti = ora_raw.split(":")
            if len(ora_parti) >= 2:
                ora_formattata = f"{ora_parti[0].zfill(2)}:{ora_parti[1].zfill(2)}"
            else:
                ora_formattata = ora_raw

            item_ora = QTableWidgetItem(ora_formattata)
            item_ora.setFlags(item_ora.flags() ^ Qt.ItemIsEditable)

            if hasattr(style, "FONT_INPUT"):
                item_ora.setFont(style.FONT_INPUT)

            self.table.setItem(row_idx, 1, item_ora)

            # --- Paziente, Telefono, Note ---
            for col_idx, chiave in enumerate(
                ["paziente", "telefono", "note"], start=2
            ):
                valore = str(app.get(chiave, "")) if app.get(chiave) else ""
                item = QTableWidgetItem(valore)
                item.setFlags(item.flags() ^ Qt.ItemIsEditable)

                if hasattr(style, "FONT_INPUT"):
                    item.setFont(style.FONT_INPUT)

                self.table.setItem(row_idx, col_idx, item)

            # --- Colonna Prezzo (chiave 'prezzi' del database) ---
            valore_prezzo = app.get("prezzi")
            prezzo_str = str(valore_prezzo) if valore_prezzo is not None else ""
            item_prezzo = QTableWidgetItem(prezzo_str)
            item_prezzo.setFlags(item_prezzo.flags() ^ Qt.ItemIsEditable)

            if hasattr(style, "FONT_INPUT"):
                item_prezzo.setFont(style.FONT_INPUT)

            self.table.setItem(row_idx, 5, item_prezzo)

    def filtra_appuntamenti(self):
        """
        Filtra la lista in base al testo immesso nella ricerca E
        ai filtri di Mese ed Anno selezionati.
        Assume che 'data_appuntamento' sia in formato 'YYYY-MM-DD'.
        """
        testo = self.input_ricerca.text().lower().strip()
        mese_selezionato = self.combo_mese.currentData()  # E.g. "05" o None
        anno_selezionato = self.combo_anno.currentData()  # E.g. "2024" o None

        filtrati = []
        for app in self.tutti_appuntamenti:
            data_str = str(app.get("data_appuntamento", ""))  # Formato YYYY-MM-DD
            
            # --- Filtro Mese e Anno ---
            if mese_selezionato or anno_selezionato:
                qdate = QDate.fromString(data_str, "yyyy-MM-dd")
                if qdate.isValid():
                    if mese_selezionato and f"{qdate.month():02d}" != mese_selezionato:
                        continue
                    if anno_selezionato and str(qdate.year()) != anno_selezionato:
                        continue
                else:
                    # Se la data non è valida e un filtro data è attivo, la escludiamo
                    continue

            # --- Filtro Testo ---
            if testo:
                match_paziente = testo in str(app.get("paziente", "")).lower()
                match_telefono = testo in str(app.get("telefono", "")).lower()
                match_note = testo in str(app.get("note", "")).lower()
                match_data = testo in data_str.lower()
                match_prezzo = testo in str(app.get("prezzi", "")).lower()

                if not (match_paziente or match_telefono or match_note or match_data or match_prezzo):
                    continue

            filtrati.append(app)

        self.aggiorna_tabella(filtrati)

    def elimina_appuntamento(self):
        """Gestisce l'eliminazione dell'appuntamento selezionato con richiesta al DB."""
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona prima una riga dalla tabella!"
            )
            return

        app_id = self.table.item(selected_row, 0).data(Qt.UserRole)
        paziente = self.table.item(selected_row, 2).text()

        conferma = QMessageBox.question(
            self,
            "Conferma Eliminazione",
            f"Sei sicuro di voler eliminare l'appuntamento di '{paziente}'?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if conferma == QMessageBox.Yes:
            try:
                db.delete_appuntamento(app_id)
                self.richiedi_aggiornamento.emit()
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Errore Eliminazione",
                    f"Errore durante la cancellazione:\n{e}",
                )

    def richiedi_ricarica_dati(self):
        """Emette il segnale per ricaricare i dati nel main window."""
        self.richiedi_aggiornamento.emit()