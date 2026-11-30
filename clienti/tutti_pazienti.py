from datetime import datetime

from core import db
from core import style
from PySide6.QtCore import QDate, QEvent, QPoint, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFrame,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QMessageBox,
    QProxyStyle,
    QPushButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from interfaccia.widgets_utili import abilita_toggle_deseleziona_riga, installa_deselezione_al_clic
from core.style import FONT_BUTTON
from PySide6.QtGui import QBrush, QColor, QIcon
from PySide6.QtCore import QSize


class _SenzaContorno(QProxyStyle):
    """La tabella non disegna il riquadro nero intorno alla cella sotto il mouse."""

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect:
            return
        super().drawPrimitive(element, option, painter, widget)


_STILE_TENDINA = """
    QComboBox {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 8px 12px;
        color: #3F382E;
        font-family: Arial;
    }
    QComboBox:focus {
        border: 2px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QComboBox::drop-down {
        width: 0px;
        border: none;
    }
    QComboBox::down-arrow {
        image: none;
        width: 0px;
        height: 0px;
        border: none;
    }
"""

_STILE_LISTA_TENDINA = """
    QListView {
        background-color: #FFFFFF;
        color: #3F382E;
        border: none;
        outline: none;
        font-family: Arial;
        font-size: 12pt;
    }
    QListView::item {
        min-height: 28px;
        padding: 4px 12px;
        color: #3F382E;
    }
    QListView::item:hover {
        background-color: #F6F1E8;
    }
    QListView::item:selected {
        background-color: #F5EBD8;
        color: #26221C;
    }
    QScrollBar:vertical {
        background: transparent;
        width: 0px;
        height: 0px;
        margin: 0;
        border: none;
    }
    QScrollBar::handle:vertical,
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {
        height: 0px;
        width: 0px;
        background: none;
        border: none;
        image: none;
    }
"""


class TendinaFiltro(QComboBox):
    """Mese e anno: la lista si apre sotto, mostra 8 voci e il resto si scorre."""

    _VOCI_VISIBILI = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(_STILE_TENDINA)
        self.setMaxVisibleItems(self._VOCI_VISIBILI)
        vista = QListView(self)
        vista.setStyleSheet(_STILE_LISTA_TENDINA)
        self._stile_lista = style.StileComeWindows()
        vista.setStyle(self._stile_lista)
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setView(vista)
        if hasattr(style, "FONT_INPUT"):
            self.setFont(style.FONT_INPUT)
            vista.setFont(style.FONT_INPUT)

    def showPopup(self):
        super().showPopup()
        self._sistema_tendina()
        QTimer.singleShot(0, self._nascondi_frecce)
        QTimer.singleShot(40, self._nascondi_frecce)

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self._nascondi_frecce()
        return False

    def _nascondi_frecce(self):
        if getattr(self, "_nascondo", False):
            return
        self._nascondo = True
        try:
            self._nascondi_frecce_ora()
        finally:
            self._nascondo = False

    def _nascondi_frecce_ora(self):
        vista = self.view()
        if vista is None:
            return
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenitore = vista.parentWidget()
        if contenitore is None:
            return
        if not getattr(self, "_filtro_tendina", False):
            contenitore.installEventFilter(self)
            self._filtro_tendina = True
        for figlio in contenitore.findChildren(QWidget):
            if figlio is vista or figlio is vista.viewport():
                continue
            nome = figlio.metaObject().className() if figlio.metaObject() is not None else ""
            if "Scroller" in nome or "ScrollBar" in nome:
                figlio.hide()
                figlio.setFixedSize(0, 0)
                figlio.setMaximumHeight(0)

    def _sistema_tendina(self):
        vista = self.view()
        if vista is None:
            return
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for barra in (vista.verticalScrollBar(), vista.horizontalScrollBar()):
            if barra is None:
                continue
            barra.hide()
            barra.setFixedWidth(0)
            barra.setFixedHeight(0)
        popup = vista.window()
        if popup is None or popup is self.window() or not popup.isVisible():
            return
        contenitore = vista.parentWidget()
        if contenitore is not None:
            contenitore.setStyle(self._stile_lista)
            for figlio in contenitore.findChildren(QWidget):
                if figlio is vista or figlio is vista.viewport():
                    continue
                nome = figlio.metaObject().className() if figlio.metaObject() is not None else ""
                if "Scroller" in nome or "ScrollBar" in nome:
                    figlio.hide()
                    figlio.setFixedSize(0, 0)
                    figlio.setMaximumHeight(0)
        riga = vista.sizeHintForRow(0)
        if riga < 1:
            riga = 32
        visibili = min(self._VOCI_VISIBILI, max(1, self.count()))
        altezza_lista = riga * visibili
        vista.setFixedHeight(altezza_lista)
        extra = popup.frameWidth() * 2
        altezza = altezza_lista + extra
        sotto = self.mapToGlobal(QPoint(0, self.height()))
        larghezza = max(self.width(), popup.width())
        popup.setStyleSheet(
            "QWidget { background-color: #FFFFFF; border: 1px solid #E4DCCB; border-radius: 10px; }"
            "QAbstractButton { height: 0px; max-height: 0px; border: none; background: transparent; }"
            "QScrollBar { width: 0px; height: 0px; background: transparent; }"
        )
        popup.setGeometry(sotto.x(), sotto.y(), larghezza, altezza)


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

        self.combo_mese = TendinaFiltro()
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

        self.combo_anno = TendinaFiltro()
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
            self.table.setStyleSheet(
                style.TABELLA_STYLE
                + """
                QTableWidget { outline: none; }
                QTableWidget::item,
                QTableWidget::item:hover,
                QTableWidget::item:selected,
                QTableWidget::item:focus {
                    border: none;
                    outline: none;
                }
                QTableWidget::item:selected,
                QTableWidget::item:selected:hover {
                    background-color: #E2C57A;
                    color: #26221C;
                }
                """
            )
        self.table.setStyle(_SenzaContorno(self.table.style()))
        self.table.itemSelectionChanged.connect(self._colora_righe_selezionate)
        if hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        intestazione = self.table.horizontalHeader()
        intestazione.setStretchLastSection(False)
        intestazione.setSectionResizeMode(0, QHeaderView.Fixed)
        intestazione.setSectionResizeMode(1, QHeaderView.Fixed)
        intestazione.setSectionResizeMode(2, QHeaderView.Fixed)
        intestazione.setSectionResizeMode(3, QHeaderView.Fixed)
        intestazione.setSectionResizeMode(4, QHeaderView.Stretch)
        intestazione.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 130)
        self.table.setColumnWidth(1, 78)
        self.table.setColumnWidth(2, 300)
        self.table.setColumnWidth(3, 160)
        self.table.setColumnWidth(5, 110)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        righe = self.table.verticalHeader()
        righe.setSectionResizeMode(QHeaderView.Fixed)
        righe.setDefaultSectionSize(36)
        righe.setMinimumSectionSize(36)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.MultiSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        style.colora_colonna_numeri(self.table)
        self._blocco_nome = False
        self.table.itemChanged.connect(self._cliente_rinominato)
        self._toggle_riga = abilita_toggle_deseleziona_riga(
            self.table,
            on_double_click_cella=self._doppio_click_cella,
            dopo_selezione=self._colora_righe_selezionate,
            colonne_doppio_senza_selezione=(4, 5),
        )

        layout_principale.addWidget(self.table)

        # --- 4. CREAZIONE KPI CARD PER MARIO ---
        self.kpi_card_mario = QFrame()
        self.kpi_card_mario.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E4DCCB;
                border-radius: 12px;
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
        btn_mario_titolo.setStyleSheet("color: #8A7F6D; border: none; background: transparent; text-align: left;")
        kpi_layout_mario.addWidget(btn_mario_titolo)

        self.lbl_kpi_mario_valore = QLabel("€ 0,00")
        
        font_valore = getattr(style, "FONT_TITLE", style.FONT_FORM) if hasattr(style, "FONT_FORM") else None
        if font_valore:
            self.lbl_kpi_mario_valore.setFont(font_valore)
        self.lbl_kpi_mario_valore.setStyleSheet("color: #26221C; font-weight: bold; border: none; background: transparent;")
        kpi_layout_mario.addWidget(self.lbl_kpi_mario_valore)

        # --- 5. CREAZIONE KPI CARD PER DANIELA ---
        self.kpi_card_daniela = QFrame()
        self.kpi_card_daniela.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E4DCCB;
                border-radius: 12px;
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
        btn_daniela_titolo.setStyleSheet("color: #8A7F6D; border: none; background: transparent; text-align: left;")
        kpi_layout_daniela.addWidget(btn_daniela_titolo)

        self.lbl_kpi_daniela_valore = QLabel("€ 0,00")
        if font_valore:
            self.lbl_kpi_daniela_valore.setFont(font_valore)
        self.lbl_kpi_daniela_valore.setStyleSheet("color: #26221C; font-weight: bold; border: none; background: transparent;")
        kpi_layout_daniela.addWidget(self.lbl_kpi_daniela_valore)

        # --- 6. BARRA IN BASSO (KPI Mario, KPI Daniela a sinistra, Elimina a destra) ---
        bottom_layout = QHBoxLayout()
        
        bottom_layout.addWidget(self.kpi_card_mario)
        bottom_layout.addWidget(self.kpi_card_daniela)
        
        # Spaziatore flessibile nel mezzo
        bottom_layout.addStretch()

        self.btn_riepilogo = QPushButton("Riepilogo mese")
        self.btn_riepilogo.setFont(FONT_BUTTON)
        if hasattr(style, "BTN_CONFERMA"):
            self.btn_riepilogo.setStyleSheet(style.BTN_CONFERMA)
        self.btn_riepilogo.clicked.connect(self.scarica_riepilogo_mese)
        self.btn_riepilogo.hide()

        # Pulsante Elimina a destra
        self.btn_elimina = QPushButton(" Elimina Selezionati")
        self.btn_elimina.setFont(FONT_BUTTON)
        self.btn_elimina.setIcon(QIcon("image/cestino.png"))
        self.btn_elimina.setIconSize(QSize(35, 35))
        if hasattr(style, "BTN_ELIMINA_STYLE"):
            self.btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        self.btn_elimina.clicked.connect(self.elimina_appuntamento)

        misura = self.btn_elimina.sizeHint()
        self.btn_riepilogo.setFixedSize(misura)
        self.btn_elimina.setFixedSize(misura)
        bottom_layout.addWidget(self.btn_riepilogo)
        bottom_layout.addWidget(self.btn_elimina)
        layout_principale.addLayout(bottom_layout)
        installa_deselezione_al_clic([self.table], [self.btn_elimina])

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
        self._blocco_nome = True
        self.table.blockSignals(True)
        try:
            self._riempi_tabella(dati)
        finally:
            self.table.blockSignals(False)
            self._blocco_nome = False

    def _riempi_tabella(self, dati):
        from PySide6.QtGui import QColor

        self.table.setRowCount(0)

        # Colori pastello ancora più chiari e delicati
        colore_mario = QColor("#F5EBD8")
        colore_daniela = QColor("#EBCFC0")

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

            # --- Cliente, Telefono ---
            for col_idx, chiave in enumerate(["cliente", "telefono"], start=2):
                valore = str(app.get(chiave, "")) if app.get(chiave) else ""
                item = QTableWidgetItem(valore)
                if chiave != "cliente":
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)

                if hasattr(style, "FONT_INPUT"):
                    item.setFont(style.FONT_INPUT)

                self.table.setItem(row_idx, col_idx, item)

            nota_completa = str(app.get("note") or "")
            item_note = QTableWidgetItem(self._ultima_nota(nota_completa))
            item_note.setFlags(item_note.flags() ^ Qt.ItemIsEditable)
            item_note.setToolTip(nota_completa)
            if hasattr(style, "FONT_INPUT"):
                item_note.setFont(style.FONT_INPUT)
            self.table.setItem(row_idx, 4, item_note)

            # --- Prezzo ---
            valore_prezzo = app.get("prezzi")
            if valore_prezzo is not None and str(valore_prezzo).strip() != "":
                try:
                    # Pulisce la stringa rimuovendo simboli esistenti ed effettuando il parsing numerico
                    prezzo_pulito = str(valore_prezzo).replace("€", "").replace(",", ".").strip()
                    prezzo_num = float(prezzo_pulito)
                    prezzo_str = f"€ {prezzo_num:.2f}"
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
            for col in range(self.table.columnCount()):
                cell_item = self.table.item(row_idx, col)
                if cell_item:
                    cell_item.setData(Qt.UserRole + 1, colore_sfondo)
                    if colore_sfondo:
                        cell_item.setBackground(colore_sfondo)

    def _ultima_nota(self, testo):
        """In tabella si vede per intero solo l'ultima nota scritta."""
        righe = [riga.strip() for riga in str(testo or "").splitlines() if riga.strip()]
        if not righe:
            return ""
        return righe[-1]

    def _colora_righe_selezionate(self):
        """La riga scelta diventa dorata. Le altre tornano al colore dell'operatore."""
        colore_scelta = QColor("#E2C57A")
        scelte = {indice.row() for indice in self.table.selectionModel().selectedRows()}
        for row in range(self.table.rowCount()):
            scelta = row in scelte
            for col in range(self.table.columnCount()):
                cell = self.table.item(row, col)
                if cell is None:
                    continue
                if scelta:
                    cell.setBackground(colore_scelta)
                    continue
                base = cell.data(Qt.UserRole + 1)
                if isinstance(base, QColor):
                    cell.setBackground(base)
                else:
                    cell.setBackground(QBrush(Qt.BrushStyle.NoBrush))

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
        self._filtrati = filtrati
        if hasattr(self, "btn_riepilogo"):
            self.btn_riepilogo.setVisible(mese_selezionato is not None)

        self.aggiorna_tabella(filtrati)

    def _prezzo_numero(self, valore):
        if valore is None or str(valore).strip() == "":
            return 0.0
        try:
            return float(str(valore).replace("€", "").replace(",", ".").strip())
        except (ValueError, TypeError):
            return 0.0

    def _euro(self, valore):
        testo = f"{valore:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"€ {testo}"

    def scarica_riepilogo_mese(self):
        """PDF del mese scelto: data, prezzo e totale in fondo."""
        if self.combo_mese.currentData() is None:
            return
        mese = self.combo_mese.currentText().strip().lower().replace(" ", "")
        anno = self.combo_anno.currentData()
        if not anno:
            anni = []
            for app in getattr(self, "_filtrati", []):
                qdate = QDate.fromString(str(app.get("data_appuntamento", ""))[:10], "yyyy-MM-dd")
                if qdate.isValid():
                    anni.append(qdate.year())
            anno = str(max(anni)) if anni else str(QDate.currentDate().year())
        titolo = f"Riepilogo {self.combo_mese.currentText()} {anno}"
        nome = f"riepilogo_{mese}{anno}.pdf"
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva riepilogo del mese", nome, "PDF (*.pdf)"
        )
        if not percorso:
            return
        if not percorso.lower().endswith(".pdf"):
            percorso += ".pdf"
        righe = sorted(
            getattr(self, "_filtrati", []),
            key=lambda app: str(app.get("data_appuntamento", "")),
        )
        try:
            self._scrivi_pdf_riepilogo(percorso, titolo, righe)
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile creare il PDF:\n{e}")
            return
        self._pdf_salvato()

    def _pdf_salvato(self):
        """Conferma grande, con i colori dell'app."""
        from PySide6.QtGui import QFont
        from PySide6.QtWidgets import QDialog

        dlg = QDialog(self)
        dlg.setWindowTitle("Riepilogo mese")
        dlg.setFixedSize(380, 180)
        dlg.setStyleSheet("QDialog { background-color: #FFFFFF; }")
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)
        testo = QLabel("PDF salvato.")
        testo.setAlignment(Qt.AlignCenter)
        testo.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        testo.setStyleSheet("color: #26221C; background: transparent; border: none;")
        layout.addWidget(testo, 1)
        ok = QPushButton("OK")
        ok.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        ok.setCursor(Qt.PointingHandCursor)
        ok.setFixedHeight(42)
        ok.setStyleSheet(
            "QPushButton { background-color: #26221C; color: #FFFFFF; border: none; border-radius: 12px; }"
            "QPushButton:hover { background-color: #B08D3E; }"
            "QPushButton:pressed { background-color: #8F6F2C; }"
        )
        ok.clicked.connect(dlg.accept)
        layout.addWidget(ok)
        dlg.exec()

    def _scrivi_pdf_riepilogo(self, percorso, titolo, righe):
        import os
        from PySide6.QtCore import QRect
        from PySide6.QtGui import (
            QColor, QFont, QFontMetrics, QImage, QPageSize, QPainter, QPdfWriter, QPen, QPixmap,
        )

        writer = QPdfWriter(percorso)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setResolution(120)
        writer.setTitle(titolo)
        painter = QPainter(writer)
        if not painter.isActive():
            raise RuntimeError("Impossibile creare il file PDF.")

        larghezza = writer.width()
        altezza = writer.height()
        margine = 48
        y = 36
        font_titolo = QFont("Arial", 22)
        font_titolo.setBold(True)
        font_sezione = QFont("Arial", 16)
        font_sezione.setBold(True)
        font_testo = QFont("Arial", 13)
        font_header = QFont("Arial", 13)
        font_header.setBold(True)
        font_totale = QFont("Arial", 14)
        font_totale.setBold(True)
        font_pagina = QFont("Arial", 11)
        crema = QColor(style.COLOR_CREAM)
        bianco = QColor(style.COLOR_PANEL)
        testo = QColor("#000000")
        bordo = QColor(style.COLOR_BORDER)
        oro = QColor(style.COLOR_ACCENT)
        oro_tenue = QColor(style.COLOR_GOLD_TINT)
        riga_alt = QColor("#FBF8F1")
        colore_mario = QColor("#F5EBD8")
        colore_daniela = QColor("#EBCFC0")
        sinistra = margine
        tabella_w = larghezza - 2 * margine
        col_data = int(tabella_w * 0.24)
        col_prezzo = int(tabella_w * 0.24)
        col_cliente = tabella_w - col_data - col_prezzo
        riga_h = 46
        pagina = 1
        limite_y = altezza - margine - 20

        def disegna_numero_pagina():
            painter.setPen(testo)
            painter.setFont(font_pagina)
            painter.drawText(
                0, altezza - 36, larghezza, 24,
                Qt.AlignHCenter | Qt.AlignVCenter, str(pagina),
            )

        def nuova_pagina():
            nonlocal y, pagina
            disegna_numero_pagina()
            writer.newPage()
            pagina += 1
            y = margine

        def accorcia(font, frase, spazio):
            return QFontMetrics(font).elidedText(str(frase), Qt.TextElideMode.ElideRight, max(20, spazio))

        def disegna_logo():
            nonlocal y
            from core.percorsi import risorsa
            pixmap = QPixmap()
            for cartella in (
                risorsa("image", "logo_10.5.png"),
                os.path.join("image", "logo_10.5.png"),
            ):
                if os.path.isfile(cartella):
                    pixmap = QPixmap(cartella)
                    if not pixmap.isNull():
                        break
            if pixmap.isNull():
                return
            altezza_logo = 150
            nitido = pixmap.scaledToHeight(altezza_logo * 3, Qt.TransformationMode.SmoothTransformation)
            quadro = QImage(nitido.size(), QImage.Format.Format_RGB32)
            quadro.fill(Qt.GlobalColor.white)
            pennello = QPainter(quadro)
            pennello.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            pennello.drawPixmap(0, 0, nitido)
            pennello.end()
            pronto = QPixmap.fromImage(quadro)
            larghezza_logo = int(pronto.width() * altezza_logo / pronto.height())
            x = (larghezza - larghezza_logo) // 2
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawPixmap(QRect(x, y, larghezza_logo, altezza_logo), pronto)
            y += altezza_logo + 18

        def intestazione_tabella():
            nonlocal y
            painter.fillRect(sinistra, y, tabella_w, riga_h, crema)
            painter.setPen(QPen(bordo, 1))
            painter.drawRect(sinistra, y, tabella_w, riga_h)
            painter.drawLine(sinistra + col_data, y, sinistra + col_data, y + riga_h)
            painter.drawLine(
                sinistra + col_data + col_cliente, y,
                sinistra + col_data + col_cliente, y + riga_h,
            )
            painter.setPen(QPen(oro, 2))
            painter.drawLine(sinistra, y + riga_h - 1, sinistra + tabella_w, y + riga_h - 1)
            painter.setPen(testo)
            painter.setFont(font_header)
            painter.drawText(sinistra + 16, y, col_data - 24, riga_h, Qt.AlignVCenter | Qt.AlignLeft, "Data")
            painter.drawText(
                sinistra + col_data + 12, y, col_cliente - 20, riga_h,
                Qt.AlignVCenter | Qt.AlignLeft, "Cliente",
            )
            painter.drawText(
                sinistra + col_data + col_cliente, y, col_prezzo - 16, riga_h,
                Qt.AlignVCenter | Qt.AlignRight, "Prezzo",
            )
            y += riga_h

        def riga_tabella(testo_data, testo_cliente, testo_prezzo, sfondo, grassetto=False):
            nonlocal y
            font = font_totale if grassetto else font_testo
            painter.fillRect(sinistra, y, tabella_w, riga_h, sfondo)
            painter.setPen(QPen(bordo, 1))
            painter.drawRect(sinistra, y, tabella_w, riga_h)
            painter.drawLine(sinistra + col_data, y, sinistra + col_data, y + riga_h)
            painter.drawLine(
                sinistra + col_data + col_cliente, y,
                sinistra + col_data + col_cliente, y + riga_h,
            )
            painter.setPen(testo)
            painter.setFont(font)
            painter.drawText(sinistra + 16, y, col_data - 24, riga_h, Qt.AlignVCenter | Qt.AlignLeft, testo_data)
            painter.drawText(
                sinistra + col_data + 12, y, col_cliente - 20, riga_h,
                Qt.AlignVCenter | Qt.AlignLeft, accorcia(font, testo_cliente, col_cliente - 20),
            )
            painter.drawText(
                sinistra + col_data + col_cliente, y, col_prezzo - 16, riga_h,
                Qt.AlignVCenter | Qt.AlignRight, testo_prezzo,
            )
            y += riga_h

        def sezione(nome, colore, elenco):
            nonlocal y
            altezza_blocco = 54 + riga_h * 2
            if y + altezza_blocco > limite_y:
                nuova_pagina()
            painter.setPen(testo)
            painter.setFont(font_sezione)
            painter.fillRect(sinistra, y, tabella_w, 50, colore)
            painter.setPen(QPen(oro, 1))
            painter.drawRect(sinistra, y, tabella_w, 50)
            painter.setPen(testo)
            painter.drawText(sinistra + 16, y, tabella_w - 32, 50, Qt.AlignVCenter | Qt.AlignLeft, nome)
            y += 62
            intestazione_tabella()
            totale = 0.0
            if not elenco:
                riga_tabella("—", "Nessun cliente in questo mese.", "", bianco)
            for indice, app in enumerate(elenco):
                if y + riga_h > limite_y:
                    nuova_pagina()
                    intestazione_tabella()
                data_raw = str(app.get("data_appuntamento", ""))[:10]
                qdate = QDate.fromString(data_raw, "yyyy-MM-dd")
                data = qdate.toString("dd/MM/yyyy") if qdate.isValid() else data_raw
                prezzo = self._prezzo_numero(app.get("prezzi"))
                totale += prezzo
                riga_tabella(
                    data,
                    str(app.get("cliente") or "").strip(),
                    self._euro(prezzo),
                    riga_alt if indice % 2 else bianco,
                )
            if y + riga_h > limite_y:
                nuova_pagina()
            painter.fillRect(sinistra, y, tabella_w, riga_h, oro_tenue)
            painter.setPen(QPen(oro, 1))
            painter.drawRect(sinistra, y, tabella_w, riga_h)
            painter.setPen(testo)
            painter.setFont(font_totale)
            painter.drawText(
                sinistra + 16, y, col_data + col_cliente - 28, riga_h,
                Qt.AlignVCenter | Qt.AlignLeft, f"Totale {nome}",
            )
            painter.drawText(
                sinistra + col_data + col_cliente, y, col_prezzo - 16, riga_h,
                Qt.AlignVCenter | Qt.AlignRight, self._euro(totale),
            )
            y += riga_h + 28
            return totale

        def del_operatore(nome):
            trovati = [
                app for app in righe
                if nome in str(app.get("operatore", "")).lower()
            ]
            trovati.sort(key=lambda app: (
                str(app.get("data_appuntamento", "")),
                str(app.get("ora_appuntamento", "")),
            ))
            return trovati

        disegna_logo()
        painter.setPen(oro)
        painter.drawLine(sinistra, y, sinistra + tabella_w, y)
        y += 16
        painter.setPen(testo)
        painter.setFont(font_titolo)
        painter.drawText(sinistra, y, tabella_w, 40, Qt.AlignHCenter | Qt.AlignVCenter, titolo)
        y += 56
        totale_mario = sezione("Mario", colore_mario, del_operatore("mario"))
        totale_daniela = sezione("Daniela", colore_daniela, del_operatore("daniela"))
        if y + riga_h > limite_y:
            nuova_pagina()
        painter.fillRect(sinistra, y, tabella_w, riga_h, crema)
        painter.setPen(QPen(oro, 2))
        painter.drawRect(sinistra, y, tabella_w, riga_h)
        painter.setPen(testo)
        painter.setFont(font_totale)
        painter.drawText(
            sinistra + 16, y, col_data + col_cliente - 28, riga_h,
            Qt.AlignVCenter | Qt.AlignLeft,
            f"Totale {self.combo_mese.currentText().strip()}",
        )
        painter.drawText(
            sinistra + col_data + col_cliente, y, col_prezzo - 16, riga_h,
            Qt.AlignVCenter | Qt.AlignRight, self._euro(totale_mario + totale_daniela),
        )
        disegna_numero_pagina()
        painter.end()

    def _app_dalla_riga(self, row):
        item = self.table.item(row, 0)
        if item is None:
            return None
        app_id = item.data(Qt.UserRole)
        for app in self.tutti_appuntamenti:
            if app.get("id") == app_id:
                return app
        return None

    def _doppio_click_cella(self, row, column):
        app = self._app_dalla_riga(row)
        if not app:
            return False
        if column == 2:
            item = self.table.item(row, 2)
            if item is not None:
                self.table.editItem(item)
            return True
        if column == 4:
            self._modifica_nota(app)
            return True
        if column == 5:
            self._modifica_servizi(app)
            return True
        return False

    def _modifica_nota(self, app):
        from clienti.aggiungi_nota import AggiungiNotaDialog
        from PySide6.QtWidgets import QDialog

        nome = str(app.get("cliente") or "").strip()
        data = str(app.get("data_appuntamento") or "")[:10]
        nota = str(app.get("note") or "")
        dialog = AggiungiNotaDialog(nome, parent=self, nota_iniziale=nota)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            db.sincronizza_nota_giorno(
                nome, data, dialog.testo_inserito, app_id=app.get("id")
            )
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile aggiornare la nota:\n{e}")
            return
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None:
            finestra.nota_giorno_locale(nome, data, dialog.testo_inserito, app_id=app.get("id"), ridisegna=False)
        self._aggiorna_senza_selezione()

    def _modifica_servizi(self, app):
        from prodotti.servizio import DialogSelezioneServizi

        dialog = DialogSelezioneServizi(
            parent=self,
            servizi_selezionati=app.get("servizi_selezionati"),
        )
        if not dialog.exec():
            return
        try:
            servizi = dialog.get_servizi_selezionati()
            db.aggiorna_prezzo_appuntamento(
                app.get("id"),
                dialog.get_prezzo_finale(),
                servizi,
            )
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile aggiornare i servizi:\n{e}")
            return
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None:
            finestra.unisci_appuntamento_locale({
                "id": app.get("id"),
                "prezzi": dialog.get_prezzo_finale(),
                "servizi_selezionati": servizi,
            }, ridisegna=False)
        self._aggiorna_senza_selezione()

    def _cliente_rinominato(self, item):
        """Il nome scritto nella colonna Cliente vale per tutta la persona."""
        if self._blocco_nome or item is None or item.column() != 2:
            return
        app = self._app_dalla_riga(item.row())
        if not app:
            return
        nuovo = item.text().strip()
        vecchio = str(app.get("cliente") or "").strip()
        telefono = str(app.get("telefono") or "")
        if not nuovo or nuovo == vecchio:
            if item.text() != vecchio:
                self._blocco_nome = True
                item.setText(vecchio)
                self._blocco_nome = False
            return
        try:
            db.rinomina_persona(vecchio, telefono, nuovo)
        except Exception as e:
            QMessageBox.critical(self, "Errore", "Impossibile aggiornare il nome:\n{errore}".format(errore=e))
            self._blocco_nome = True
            item.setText(vecchio)
            self._blocco_nome = False
            return
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None:
            finestra.rinomina_appuntamenti_locali(vecchio, telefono, nuovo, ridisegna=False)
        self._aggiorna_senza_selezione()

    def _momento_appuntamento(self, app):
        data = str(app.get("data_appuntamento") or "")[:10]
        ora = str(app.get("ora_appuntamento") or "00:00")[:5]
        try:
            return datetime.strptime("{data} {ora}".format(data=data, ora=ora), "%Y-%m-%d %H:%M")
        except ValueError:
            return None

    def _va_avvisato(self, app):
        """Dal giorno e dall'ora attuali in poi si manda l'annullamento."""
        momento = self._momento_appuntamento(app)
        if momento is None:
            return False
        adesso = datetime.now().replace(second=0, microsecond=0)
        return momento >= adesso

    def _data_messaggio(self, valore):
        if isinstance(valore, QDate) and valore.isValid():
            return valore
        if hasattr(valore, "year") and hasattr(valore, "month") and hasattr(valore, "day"):
            return QDate(int(valore.year), int(valore.month), int(valore.day))
        testo = str(valore or "").strip()[:10]
        for fmt in ("yyyy-MM-dd", "dd/MM/yyyy"):
            data = QDate.fromString(testo, fmt)
            if data.isValid():
                return data
        return QDate.currentDate()

    def elimina_appuntamento(self):
        """Gestisce l'eliminazione degli appuntamenti selezionati."""
        selected_indexes = self.table.selectedIndexes()
        if not selected_indexes:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona prima almeno una riga dalla tabella!"
            )
            return

        selezionati = []
        visti = set()
        for row in sorted(set(index.row() for index in selected_indexes)):
            app = self._app_dalla_riga(row)
            if not app or app.get("id") in visti:
                continue
            visti.add(app.get("id"))
            selezionati.append(app)
        if not selezionati:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona prima almeno una riga dalla tabella!"
            )
            return

        conferma = QMessageBox.question(
            self,
            "Conferma Eliminazione",
            "Sei sicuro di voler eliminare i {n} appuntamenti selezionati?".format(
                n=len(selezionati)
            ),
            QMessageBox.Yes | QMessageBox.No,
        )
        if conferma != QMessageBox.Yes:
            return

        senza_messaggio = [app for app in selezionati if not self._va_avvisato(app)]
        con_messaggio = [app for app in selezionati if self._va_avvisato(app)]

        try:
            for app in senza_messaggio:
                db.delete_appuntamento(app["id"])
                self._togli_locale(app["id"])
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore Eliminazione",
                "Errore durante la cancellazione:\n{errore}".format(errore=e),
            )
            self._aggiorna_senza_selezione()
            return

        if not con_messaggio:
            self._aggiorna_senza_selezione()
            return

        self._accoda_annullamenti(con_messaggio)

    def _accoda_annullamenti(self, con_messaggio):
        from appuntamenti.nuovo_appuntamento import testo_promemoria_whatsapp

        for app in con_messaggio:
            cliente = str(app.get("cliente", ""))
            telefono = str(app.get("telefono", "")).strip()
            ora_testo = str(app.get("ora_appuntamento", ""))[:5]
            operatore = str(app.get("operatore") or "Mario")
            testo = testo_promemoria_whatsapp(
                cliente,
                ora_testo,
                self._data_messaggio(app.get("data_appuntamento")),
                operatore,
                annullato=True,
            )
            try:
                db.delete_appuntamento(
                    app["id"], telefono_whatsapp=telefono, messaggio_whatsapp=testo
                )
                self._togli_locale(app["id"])
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Errore Eliminazione",
                    "Errore durante la cancellazione e l'accodamento del messaggio:\n{errore}".format(errore=e),
                )
                self._aggiorna_senza_selezione()
                return

        self._aggiorna_senza_selezione()
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        richiedi_coda = getattr(finestra, "richiedi_invio_coda_whatsapp", None)
        if richiedi_coda is not None:
            richiedi_coda()

    def _togli_locale(self, app_id):
        """Toglie un appuntamento dall'elenco già caricato, senza rileggere il database."""
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None and app_id is not None:
            finestra.togli_appuntamenti_locali([app_id], ridisegna=False)

    def _aggiorna_senza_selezione(self):
        """Dopo un'operazione le righe scelte non restano selezionate."""
        self.table.clearSelection()
        self.richiedi_aggiornamento.emit()

    def richiedi_ricarica_dati(self):
        """Emette il segnale per ricaricare i dati nel main window."""
        self.richiedi_aggiornamento.emit()
