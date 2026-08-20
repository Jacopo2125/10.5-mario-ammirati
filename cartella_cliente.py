import db
import style
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class CartellaClienteWidget(QWidget):

    # Segnale opzionale se vuoi notificare l'esterno
    dati_richiesti_aggiornamento = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tutti_appuntamenti = []
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 4, 10, 10)
        main_layout.setSpacing(6)

        # --- TITOLO ---
        lbl_titolo = QLabel("📁 Cartelle Cliente")
        if hasattr(style, "FONT_TITLE"):
            lbl_titolo.setFont(style.FONT_TITLE)
        else:
            lbl_titolo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        
        lbl_titolo.setStyleSheet(getattr(style, "STYLE_LABEL_TITOLO", "color: #2c3e50;"))
        lbl_titolo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        main_layout.addWidget(lbl_titolo)

        # --- BARRA DI RICERCA ---
        search_layout = QHBoxLayout()
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(6)

        lbl_cerca = QLabel("🔍 Cerca:")
        if hasattr(style, "FONT_INPUT"):
            lbl_cerca.setFont(style.FONT_INPUT)
        search_layout.addWidget(lbl_cerca)

        self.input_cerca = QLineEdit()
        self.input_cerca.setPlaceholderText("Cerca per nome e cognome...")
        
        if hasattr(style, "FONT_INPUT"):
            self.input_cerca.setFont(style.FONT_INPUT)

        self.input_cerca.setStyleSheet(getattr(style, "STYLE_LINE_EDIT", ""))
        self.input_cerca.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.input_cerca.textChanged.connect(self.filtra_pazienti)
        search_layout.addWidget(self.input_cerca)
        
        main_layout.addLayout(search_layout)

        # --- SPLITTER ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(getattr(style, "STYLE_SPLITTER", ""))
        splitter.setHandleWidth(0)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        main_layout.addWidget(splitter)

        # --- LISTA PAZIENTI ---
        container_lista = QWidget()
        layout_lista = QVBoxLayout(container_lista)
        layout_lista.setContentsMargins(0, 0, 4, 0)
        layout_lista.setSpacing(2)

        lbl_elenco = QLabel("Elenco Pazienti")
        if hasattr(style, "FONT_INPUT"):
            lbl_elenco.setFont(style.FONT_INPUT)
        lbl_elenco.setStyleSheet(getattr(style, "STYLE_LABEL_ELENCO", "font-weight: bold; color: #495057;"))
        layout_lista.addWidget(lbl_elenco)

        self.table_pazienti = QTableWidget()
        self.table_pazienti.setColumnCount(1)
        self.table_pazienti.setHorizontalHeaderLabels(["Nome e Cognome"])
        self.table_pazienti.setStyleSheet(getattr(style, "STYLE_TABLE_PAZIENTI", ""))
        
        if hasattr(style, "FONT_INPUT"):
            self.table_pazienti.setFont(style.FONT_INPUT)
        
        header = self.table_pazienti.horizontalHeader()
        if hasattr(style, "FONT_FORM"):
            header.setFont(style.FONT_FORM)
        elif hasattr(style, "FONT_INPUT"):
            header.setFont(style.FONT_INPUT)
            
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_pazienti.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_pazienti.setSelectionMode(QTableWidget.SingleSelection)
        self.table_pazienti.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_pazienti.setShowGrid(False)
        self.table_pazienti.itemSelectionChanged.connect(self.mostra_nota_paziente)
        
        layout_lista.addWidget(self.table_pazienti)
        splitter.addWidget(container_lista)

        # --- DETTAGLIO NOTA / CRONOLOGIA ---
        container_dettaglio = QFrame()
        container_dettaglio.setStyleSheet(getattr(style, "STYLE_CONTAINER_DETTAGLIO", ""))
        
        layout_dettaglio = QVBoxLayout(container_dettaglio)
        layout_dettaglio.setContentsMargins(4, 4, 4, 4)
        layout_dettaglio.setSpacing(4)

        self.lbl_cartella_intestazione = QLabel("📂 Seleziona un Cliente")
        if hasattr(style, "FONT_INPUT"):
            self.lbl_cartella_intestazione.setFont(style.FONT_INPUT)
        self.lbl_cartella_intestazione.setStyleSheet(getattr(style, "STYLE_LABEL_INTESTAZIONE", "font-weight: bold; color: #2c3e50;"))
        layout_dettaglio.addWidget(self.lbl_cartella_intestazione)

        self.txt_visualizza_nota = QTextEdit()
        self.txt_visualizza_nota.setReadOnly(True)
        
        if hasattr(style, "FONT_INPUT"):
            self.txt_visualizza_nota.setFont(style.FONT_INPUT)

        self.txt_visualizza_nota.setStyleSheet(getattr(style, "STYLE_TEXT_EDIT_NOTA", ""))
        layout_dettaglio.addWidget(self.txt_visualizza_nota)

        splitter.addWidget(container_dettaglio)
        
        # Dimensioni iniziali dello splitter
        splitter.setSizes([350, 650])

    def imposta_dati(self, appuntamenti):
        self.tutti_appuntamenti = appuntamenti
        self.aggiorna_tabella_pazienti()

    def aggiorna_dati_automatico(self, nuovi_appuntamenti):
        """
        Aggiorna i dati in automatico mantenendo, se possibile,
        il paziente attualmente selezionato e rinfrescando in tempo reale le note.
        """
        paziente_selezionato_corrente = None
        sel = self.table_pazienti.selectedItems()
        if sel:
            paziente_selezionato_corrente = sel[0].data(Qt.UserRole)

        self.tutti_appuntamenti = nuovi_appuntamenti
        self.aggiorna_tabella_pazienti()

        if paziente_selezionato_corrente:
            trovato = False
            for row in range(self.table_pazienti.rowCount()):
                item = self.table_pazienti.item(row, 0)
                if item and item.data(Qt.UserRole) == paziente_selezionato_corrente:
                    self.table_pazienti.selectRow(row)
                    trovato = True
                    break
            
            if trovato:
                # Forza l'aggiornamento immediato del riquadro note con i nuovi dati
                self.mostra_nota_paziente()
            else:
                self.txt_visualizza_nota.clear()
                self.lbl_cartella_intestazione.setText("📂 Seleziona un paziente")

    def aggiorna_tabella_pazienti(self):
        testo_filtro = self.input_cerca.text().lower().strip()
        
        pazienti_set = set()
        for app in self.tutti_appuntamenti:
            nome = app.get("paziente", "").strip()
            if nome:
                pazienti_set.add(nome)
        
        filtrati = [n for n in pazienti_set if testo_filtro in n.lower()]
        filtrati.sort()

        self.table_pazienti.setRowCount(len(filtrati))
        for i, nome in enumerate(filtrati):
            item = QTableWidgetItem(nome)
            item.setData(Qt.UserRole, nome)
            
            if hasattr(style, "FONT_INPUT"):
                item.setFont(style.FONT_INPUT)
                
            self.table_pazienti.setItem(i, 0, item)

    def filtra_pazienti(self):
        self.aggiorna_tabella_pazienti()

    def mostra_nota_paziente(self):
        sel = self.table_pazienti.selectedItems()
        if not sel: 
            return
        nome = sel[0].data(Qt.UserRole)
        self.lbl_cartella_intestazione.setText(f"📂 Paziente: <span style='color: #3498db;'>{nome}</span>")
        
        nota_db = db.get_nota_paziente(nome) if hasattr(db, "get_nota_paziente") else ""
        
        if nota_db:
            self.txt_visualizza_nota.setPlainText(str(nota_db))
        else:
            cronologia_note = []
            for app in self.tutti_appuntamenti:
                if app.get("paziente", "").strip().lower() == nome.lower():
                    nota_testo = app.get("note", "").strip()
                    if nota_testo:
                        data_app = app.get("data_appuntamento", "Data non specificata")
                        cronologia_note.append((data_app, nota_testo))
            
            if cronologia_note:
                cronologia_note.sort(key=lambda x: x[0], reverse=True)

                html_output = ""
                for data_ins, testo in cronologia_note:
                    if len(data_ins) == 10 and data_ins.count('-') == 2:
                        anno, mese, giorno = data_ins.split('-')
                        data_formattata = f"{giorno}-{mese}-{anno}"
                    else:
                        data_formattata = data_ins

                    html_output += f"<div style='margin-bottom: 10px;'>" \
                                   f"📅 <b>{data_formattata}</b><br>" \
                                   f"<span style='margin-left: 15px; display: block;'>{testo}</span>" \
                                   f"</div><hr style='border: 0; border-top: 1px solid #dfe6e9; margin: 6px 0;'>"
                self.txt_visualizza_nota.setHtml(html_output)
            else:
                self.txt_visualizza_nota.setHtml("<i>Nessuna nota o storico registrato per questo cliente.</i>")