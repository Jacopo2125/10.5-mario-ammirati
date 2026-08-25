from datetime import datetime
import db
import style
from aggiungi_nota import AggiungiNotaDialog  # <--- Importazione del nuovo modulo
from PySide6.QtCore import Qt, Signal, QDate
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QMessageBox,
    QDialog,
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
        self.input_cerca.textChanged.connect(self.filtra_clienti)
        search_layout.addWidget(self.input_cerca)
        
        main_layout.addLayout(search_layout)

        # --- SPLITTER ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(getattr(style, "STYLE_SPLITTER", ""))
        splitter.setHandleWidth(0)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        main_layout.addWidget(splitter)

        # --- LISTA CLIENTI ---
        container_lista = QWidget()
        layout_lista = QVBoxLayout(container_lista)
        layout_lista.setContentsMargins(0, 0, 4, 0)
        layout_lista.setSpacing(2)

        lbl_elenco = QLabel("Elenco Clienti")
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
        self.table_pazienti.itemSelectionChanged.connect(self.mostra_nota_cliente)
        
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

        self.text_and_button_container = QWidget()
        tb_layout = QVBoxLayout(self.text_and_button_container)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(0)

        self.txt_visualizza_nota = QTextEdit()
        self.txt_visualizza_nota.setReadOnly(True)
        if hasattr(style, "FONT_INPUT"):
            self.txt_visualizza_nota.setFont(style.FONT_INPUT)
        self.txt_visualizza_nota.setStyleSheet(getattr(style, "STYLE_TEXT_EDIT_NOTA", ""))
        tb_layout.addWidget(self.txt_visualizza_nota)

        layout_dettaglio.addWidget(self.text_and_button_container)

        # --- PULSANTE AGGIUNGI NOTA (+) IN BASSO A DESTRA ---
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 4, 0, 0)
        btn_layout.addStretch()  # Spinge il pulsante tutto a destra

        self.btn_aggiungi_nota = QPushButton("+")
        self.btn_aggiungi_nota.setFixedSize(60, 60)  
        
        self.btn_aggiungi_nota.setStyleSheet(getattr(style, "STYLE_BTN_AGGIUNGI_NOTA", ""))
        
        self.btn_aggiungi_nota.setToolTip("Aggiungi una nota")
        self.btn_aggiungi_nota.clicked.connect(self.aggiungi_nota_oggi)
        self.btn_aggiungi_nota.setEnabled(False)  # Disabilitato di default

        btn_layout.addWidget(self.btn_aggiungi_nota)
        layout_dettaglio.addLayout(btn_layout)
        
        splitter.addWidget(container_dettaglio)
        
        # Dimensioni iniziali dello splitter
        splitter.setSizes([350, 650])

    def imposta_dati(self, appuntamenti):
        self.tutti_appuntamenti = appuntamenti
        self.aggiorna_tabella_pazienti()

    def aggiorna_dati_automatico(self, nuevos_appuntamenti):
        cliente_selezionato_corrente = None
        sel = self.table_pazienti.selectedItems()
        if sel:
            cliente_selezionato_corrente = sel[0].data(Qt.UserRole)

        self.tutti_appuntamenti = nuevos_appuntamenti
        self.aggiorna_tabella_pazienti()

        if cliente_selezionato_corrente:
            trovato = False
            for row in range(self.table_pazienti.rowCount()):
                item = self.table_pazienti.item(row, 0)
                if item and item.data(Qt.UserRole) == cliente_selezionato_corrente:
                    self.table_pazienti.selectRow(row)
                    trovato = True
                    break
            
            if trovato:
                self.mostra_nota_cliente()
            else:
                self.txt_visualizza_nota.clear()
                self.lbl_cartella_intestazione.setText("📂 Seleziona un cliente")
                self.btn_aggiungi_nota.setEnabled(False)

    def aggiorna_tabella_pazienti(self):
        testo_filtro = self.input_cerca.text().lower().strip()
        
        clienti_set = set()
        for app in self.tutti_appuntamenti:
            nome = app.get("cliente", "").strip()
            if nome:
                clienti_set.add(nome)
        
        filtrati = [n for n in clienti_set if testo_filtro in n.lower()]
        filtrati.sort()

        self.table_pazienti.setRowCount(len(filtrati))
        for i, nome in enumerate(filtrati):
            item = QTableWidgetItem(nome)
            item.setData(Qt.UserRole, nome)
            
            if hasattr(style, "FONT_INPUT"):
                item.setFont(style.FONT_INPUT)
                
            self.table_pazienti.setItem(i, 0, item)

    def filtra_clienti(self):
        self.aggiorna_tabella_pazienti()

    def verifica_appuntamento_oggi(self, nome_cliente):
        """Restituisce True se il cliente ha almeno un appuntamento nella data odierna."""
        data_oggi_str = QDate.currentDate().toString("yyyy-MM-dd")
        for app in self.tutti_appuntamenti:
            if app.get("cliente", "").strip().lower() == nome_cliente.lower():
                data_app = app.get("data_appuntamento", "")
                if data_app == data_oggi_str:
                    return True
        return False

    def mostra_nota_cliente(self):
        sel = self.table_pazienti.selectedItems()
        if not sel:
            self.btn_aggiungi_nota.setEnabled(False)
            return
        nome = sel[0].data(Qt.UserRole)

        # Verifica se il cliente ha un appuntamento oggi per abilitare/disabilitare il pulsante +
        ha_appuntamento_oggi = self.verifica_appuntamento_oggi(nome)
        self.btn_aggiungi_nota.setEnabled(ha_appuntamento_oggi)
        
        if not ha_appuntamento_oggi:
            self.btn_aggiungi_nota.setToolTip("Impossibile aggiungere note: nessun appuntamento previsto per oggi.")
        else:
            self.btn_aggiungi_nota.setToolTip("Aggiungi nota per l'appuntamento di oggi")

        # Usa lo stile importato per l'intestazione
        intestazione_html = style.HTML_INTESTAZIONE_PAZIENTE.format(
            color=style.COLOR_ACCENT, nome=nome
        )
        self.lbl_cartella_intestazione.setText(intestazione_html)

        nota_db = (
            db.get_nota_paziente(nome) if hasattr(db, "get_nota_paziente") else ""
        )

        if nota_db:
            self.txt_visualizza_nota.setPlainText(str(nota_db))
        else:
            cronologia_note = []
            for app in self.tutti_appuntamenti:
                if app.get("cliente", "").strip().lower() == nome.lower():
                    nota_testo = app.get("note", "").strip()
                    if nota_testo:
                        data_app = app.get("data_appuntamento", "Data non specificata")
                        cronologia_note.append((data_app, nota_testo))

            if cronologia_note:
                cronologia_note.sort(key=lambda x: x[0], reverse=True)

                html_output = ""
                for data_ins, testo in cronologia_note:
                    if len(data_ins) == 10 and data_ins.count("-") == 2:
                        anno, mese, giorno = data_ins.split("-")
                        data_formattata = f"{giorno}-{mese}-{anno}"
                    else:
                        data_formattata = data_ins

                    html_output += style.HTML_NOTA_ELEMENTO.format(
                        data=data_formattata, testo=testo, border_color=style.COLOR_BORDER
                    )

                self.txt_visualizza_nota.setHtml(html_output)
            else:
                self.txt_visualizza_nota.setHtml(style.HTML_NESSUNA_NOTA)

    def aggiungi_nota_oggi(self):
        """Metodo chiamato quando si clicca sul pulsante + per inserire una nota."""
        sel = self.table_pazienti.selectedItems()
        if not sel:
            return
        nome = sel[0].data(Qt.UserRole)

        # Controllo di sicurezza extra sulla data odierna
        if not self.verifica_appuntamento_oggi(nome):
            QMessageBox.warning(
                self, 
                "Azione non consentita", 
                "Il cliente selezionato non ha alcun appuntamento programmato per oggi. Non è possibile aggiungere una nota."
            )
            self.btn_aggiungi_nota.setEnabled(False)
            return

        # --- APRE IL DIALOG PERSONALIZZATO DA aggiungi_nota.py ---
        dialog = AggiungiNotaDialog(nome, parent=self)
        if dialog.exec() == QDialog.Accepted and dialog.testo_inserito:
            testo_nota = dialog.testo_inserito
            
            # Salva la nota tramite il modulo db
            if hasattr(db, "salva_nota_paziente"):
                db.salva_nota_paziente(nome, testo_nota)
            
            # Ricarica la vista delle note per mostrare la modifica in tempo reale
            self.mostra_nota_cliente()
            
            # Emetti il segnale di aggiornamento verso l'esterno
            self.dati_richiesti_aggiornamento.emit()