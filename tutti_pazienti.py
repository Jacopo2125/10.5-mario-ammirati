import db
import style 
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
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
from style import FONT_BUTTON
from PySide6.QtGui import QIcon
from PySide6.QtCore import QSize


class TuttiPazientiWidget(QFrame):
    # Segnale emesso quando uno o più appuntamenti vengono eliminati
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

        # --- 2. BARRA DI RICERCA E FILTRI ---
        filter_bar_layout = QHBoxLayout()

        search_label = QLabel("🔍 Cerca:")
        if hasattr(style, "FONT_INPUT"):
            search_label.setFont(style.FONT_INPUT)
        filter_bar_layout.addWidget(search_label)

        self.input_ricerca = QLineEdit()
        self.input_ricerca.setPlaceholderText(
            "Cerca per nome cliente, telefono, note..."
        )
        self.input_ricerca.setClearButtonEnabled(True)
        if hasattr(style, "FONT_INPUT"):
            self.input_ricerca.setFont(style.FONT_INPUT)
        self.input_ricerca.textChanged.connect(self.filtra_appuntamenti)
        filter_bar_layout.addWidget(self.input_ricerca)

        filter_bar_layout.addSpacing(20)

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
        
        anno_corrente = QDate.currentDate().year()
        for anno in range(anno_corrente, 1989, -1):
            self.combo_anno.addItem(str(anno), str(anno))
        self.combo_anno.currentIndexChanged.connect(self.filtra_appuntamenti)
        filter_bar_layout.addWidget(self.combo_anno)

        layout_principale.addLayout(filter_bar_layout)

        # --- 3. TABELLA APPUNTAMENTI ---
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Data", "Ora", "Cliente", "Telefono", "Note", "Prezzo"]
        )
        
        if hasattr(style, "TABELLA_STYLE"):
            self.table.setStyleSheet(style.TABELLA_STYLE)
        if hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.MultiSelection)

        layout_principale.addWidget(self.table)

        # --- 4. CREAZIONE KPI CARD PER MARIO ---
        self.kpi_card_mario = QFrame()
        self.kpi_card_mario.setStyleSheet("""
            QFrame {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                padding: 6px 12px;
            }
        """)
        kpi_layout_mario = QHBoxLayout(self.kpi_card_mario)
        kpi_layout_mario.setContentsMargins(0, 0, 0, 0)

        btn_mario_titolo = QPushButton(" Totale Mario")
        btn_mario_titolo.setIcon(QIcon("image/uomo.ico"))
        btn_mario_titolo.setIconSize(QSize(35, 35))
        if hasattr(style, "FONT_FORM"):
            btn_mario_titolo.setFont(style.FONT_FORM)
        btn_mario_titolo.setStyleSheet("color: #475569; border: none; background: transparent; text-align: left;")
        kpi_layout_mario.addWidget(btn_mario_titolo)

        self.lbl_kpi_mario_valore = QLabel("€ 0,00")
        
        font_valore = getattr(style, "FONT_TITLE", style.FONT_FORM) if hasattr(style, "FONT_FORM") else None
        if font_valore:
            self.lbl_kpi_mario_valore.setFont(font_valore)
        self.lbl_kpi_mario_valore.setStyleSheet("color: #0F172A; font-weight: bold; border: none; background: transparent;")
        kpi_layout_mario.addWidget(self.lbl_kpi_mario_valore)

        # --- 5. CREAZIONE KPI CARD PER DANIELA ---
        self.kpi_card_daniela = QFrame()
        self.kpi_card_daniela.setStyleSheet("""
            QFrame {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                padding: 6px 12px;
            }
        """)
        kpi_layout_daniela = QHBoxLayout(self.kpi_card_daniela)
        kpi_layout_daniela.setContentsMargins(0, 0, 0, 0)

        btn_daniela_titolo = QPushButton(" Totale Daniela")
        btn_daniela_titolo.setIcon(QIcon("image/donna.ico"))
        btn_daniela_titolo.setIconSize(QSize(35, 35))
        if hasattr(style, "FONT_FORM"):
            btn_daniela_titolo.setFont(style.FONT_FORM)
        btn_daniela_titolo.setStyleSheet("color: #475569; border: none; background: transparent; text-align: left;")
        kpi_layout_daniela.addWidget(btn_daniela_titolo)

        self.lbl_kpi_daniela_valore = QLabel("€ 0,00")
        if font_valore:
            self.lbl_kpi_daniela_valore.setFont(font_valore)
        self.lbl_kpi_daniela_valore.setStyleSheet("color: #0F172A; font-weight: bold; border: none; background: transparent;")
        kpi_layout_daniela.addWidget(self.lbl_kpi_daniela_valore)

        # --- 6. BARRA IN BASSO (KPI Mario, KPI Daniela a sinistra, Elimina a destra) ---
        bottom_layout = QHBoxLayout()
        
        bottom_layout.addWidget(self.kpi_card_mario)
        bottom_layout.addWidget(self.kpi_card_daniela)
        
        # Spaziatore flessibile nel mezzo
        bottom_layout.addStretch()

        # Pulsante Elimina a destra
        btn_elimina = QPushButton(" Elimina Selezionati")
        btn_elimina.setFont(FONT_BUTTON) 
        
        # Imposta l'icona del cestino con dimensioni 30x30
        btn_elimina.setIcon(QIcon("image/cestino.png"))
        btn_elimina.setIconSize(QSize(35, 35))

        if hasattr(style, "BTN_ELIMINA_STYLE"):
            btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        btn_elimina.clicked.connect(self.elimina_appuntamento)

        bottom_layout.addWidget(btn_elimina)
        layout_principale.addLayout(bottom_layout)

    def imposta_dati(self, appuntamenti):
        """
        Riceve gli appuntamenti, li ordina dal più recente al meno recente
        e aggiorna la visualizzazione, preservando la selezione corrente.
        """
        IDs_selezionati = []
        selected_indexes = self.table.selectedIndexes()
        if selected_indexes:
            righe_selezionate = set(index.row() for index in selected_indexes)
            for riga in righe_selezionate:
                item = self.table.item(riga, 0)
                if item:
                    app_id = item.data(Qt.UserRole)
                    if app_id is not None:
                        IDs_selezionati.append(app_id)

        self.tutti_appuntamenti = sorted(
            appuntamenti,
            key=lambda x: (
                str(x.get("data_appuntamento", "")),
                str(x.get("ora_appuntamento", "")),
            ),
            reverse=True,
        )
        self.filtra_appuntamenti()

        if IDs_selezionati:
            for row in range(self.table.rowCount()):
                item_data = self.table.item(row, 0)
                if item_data and item_data.data(Qt.UserRole) in IDs_selezionati:
                    for col in range(self.table.columnCount()):
                        cell = self.table.item(row, col)
                        if cell:
                            cell.setSelected(True)

    def aggiorna_tabella(self, dati):
        """Popola le righe della QTableWidget applicando i colori per operatore."""
        from PySide6.QtGui import QColor
        
        self.table.setRowCount(0)

        # Colori pastello ancora più chiari e delicati
        colore_mario = QColor("#F0F9FF")    # Celestina ancora più chiara
        colore_daniela = QColor("#FCE7F3")  # Rosa chiara chiara

        for row_idx, app in enumerate(dati):
            self.table.insertRow(row_idx)

            # Rilevamento dell'operatore per il colore di sfondo
            operatore = str(app.get("operatore", "")).strip().lower()
            colore_sfondo = None
            if "mario" in operatore:
                colore_sfondo = colore_mario
            elif "daniela" in operatore:
                colore_sfondo = colore_daniela

            # --- Data ---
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

            # --- Ora ---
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

            # --- Cliente, Telefono, Note ---
            for col_idx, chiave in enumerate(
                ["cliente", "telefono", "note"], start=2
            ):
                valore = str(app.get(chiave, "")) if app.get(chiave) else ""
                item = QTableWidgetItem(valore)
                item.setFlags(item.flags() ^ Qt.ItemIsEditable)

                if hasattr(style, "FONT_INPUT"):
                    item.setFont(style.FONT_INPUT)

                self.table.setItem(row_idx, col_idx, item)

            # --- Prezzo ---
            valore_prezzo = app.get("prezzi")
            if valore_prezzo is not None and str(valore_prezzo).strip() != "":
                try:
                    # Pulisce la stringa rimuovendo simboli esistenti ed effettuando il parsing numerico
                    prezzo_pulito = str(valore_prezzo).replace("€", "").replace(",", ".").strip()
                    prezzo_num = float(prezzo_pulito)
                    # Formatta con 2 decimali e il simbolo dell'euro iniziale (es. "€ 22,00")
                    prezzo_str = f"€ {prezzo_num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                except (ValueError, TypeError):
                    prezzo_str = str(valore_prezzo)
            else:
                prezzo_str = ""

            item_prezzo = QTableWidgetItem(prezzo_str)
            item_prezzo.setFlags(item_prezzo.flags() ^ Qt.ItemIsEditable)

            if hasattr(style, "FONT_INPUT"):
                item_prezzo.setFont(style.FONT_INPUT)

            self.table.setItem(row_idx, 5, item_prezzo)

            # --- Applicazione del colore di sfondo a tutte le celle della riga ---
            if colore_sfondo:
                for col in range(self.table.columnCount()):
                    cell_item = self.table.item(row_idx, col)
                    if cell_item:
                        cell_item.setBackground(colore_sfondo)

    def filtra_appuntamenti(self):
        """Filtra la lista in base a ricerca, mese e anno, calcolando i totali separati per Mario e Daniela."""
        testo = self.input_ricerca.text().lower().strip()
        mese_selezionato = self.combo_mese.currentData()
        anno_selezionato = self.combo_anno.currentData()

        filtrati = []
        for app in self.tutti_appuntamenti:
            data_str = str(app.get("data_appuntamento", ""))
            
            if mese_selezionato or anno_selezionato:
                qdate = QDate.fromString(data_str, "yyyy-MM-dd")
                if qdate.isValid():
                    if mese_selezionato and f"{qdate.month():02d}" != mese_selezionato:
                        continue
                    if anno_selezionato and str(qdate.year()) != anno_selezionato:
                        continue
                else:
                    continue

            if testo:
                match_cliente = testo in str(app.get("cliente", "")).lower()
                match_telefono = testo in str(app.get("telefono", "")).lower()
                match_note = testo in str(app.get("note", "")).lower()
                match_data = testo in data_str.lower()
                match_prezzo = testo in str(app.get("prezzi", "")).lower()

                if not (match_cliente or match_telefono or match_note or match_data or match_prezzo):
                    continue

            filtrati.append(app)

        totale_mario = 0.0
        totale_daniela = 0.0

        for app in filtrati:
            # Sostituisci "operatore" con la chiave reale del tuo dizionario se è diversa (es. "professionista", "medico", ecc.)
            operatore = str(app.get("operatore", "")).strip().lower()
            
            valore_prezzo = app.get("prezzi")
            prezzo_num = 0.0
            if valore_prezzo is not None:
                try:
                    prezzo_pulito = str(valore_prezzo).replace("€", "").replace(",", ".").strip()
                    prezzo_num = float(prezzo_pulito)
                except (ValueError, TypeError):
                    pass

            # Controllo a quale operatore appartiene l'appuntamento
            if "mario" in operatore:
                totale_mario += prezzo_num
            elif "daniela" in operatore:
                totale_daniela += prezzo_num

        # Formattazione stringhe monetarie
        totale_mario_str = f"€ {totale_mario:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        totale_daniela_str = f"€ {totale_daniela:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        
        self.lbl_kpi_mario_valore.setText(totale_mario_str)
        self.lbl_kpi_daniela_valore.setText(totale_daniela_str)

        self.aggiorna_tabella(filtrati)

    def elimina_appuntamento(self):
        """Gestisce l'eliminazione degli appuntamenti selezionati."""
        selected_indexes = self.table.selectedIndexes()
        if not selected_indexes:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona prima almeno una riga dalla tabella!"
            )
            return

        selected_rows = sorted(list(set(index.row() for index in selected_indexes)), reverse=True)
        
        conferma = QMessageBox.question(
            self,
            "Conferma Eliminazione",
            f"Sei sicuro di voler eliminare i {len(selected_rows)} appuntamenti selezionati?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if conferma == QMessageBox.Yes:
            try:
                for row in selected_rows:
                    app_id = self.table.item(row, 0).data(Qt.UserRole)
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