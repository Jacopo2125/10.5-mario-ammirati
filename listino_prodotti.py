import sys
import os
import json
import csv
import re
import pdfplumber
import docx
import openpyxl
import mysql.connector
from dotenv import load_dotenv
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QScrollArea, QFrame, QMessageBox, QLineEdit, QGridLayout, QSizePolicy
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

# Importazione degli stili e dei QFont centralizzati dal file style.py
from style import (
    FONT_TITLE, FONT_FORM, FONT_INPUT, FONT_SERVIZI,
    STYLE_LINE_EDIT, STYLE_BTN_UPLOAD, 
)

# Carica le variabili d'ambiente dal file .env
load_dotenv()


class ProductCard(QFrame):
    """Card moderna e professionale per il singolo prodotto estratto dalla tabella"""
    def __init__(self, titolo, prezzo, descrizione=""):
        super().__init__()
        self.setObjectName("ProductCard")
        
        # Stile CSS moderno per la card con transizione e bordo hover pulito
        self.setStyleSheet("""
            QFrame#ProductCard {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
            QFrame#ProductCard:hover {
                border: 1px solid #94A3B8;
                background-color: #FAFAFA;
            }
        """)
        
        # Layout principale orizzontale
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(16)
        
        # Layout verticale per titolo e descrizione
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        info_layout.setContentsMargins(0, 0, 0, 0)
        
        # Font in grassetto semi-bold per il titolo del prodotto
        font_titolo = QFont(FONT_FORM)
        font_titolo.setBold(True)
        
        lbl_titolo = QLabel(titolo)
        lbl_titolo.setFont(font_titolo)
        lbl_titolo.setStyleSheet("color: #0F172A; border: none; background: transparent;")
        info_layout.addWidget(lbl_titolo)
        
        # Descrizione opzionale
        if descrizione and descrizione.strip() and descrizione != titolo:
            lbl_desc = QLabel(descrizione)
            lbl_desc.setFont(FONT_SERVIZI)
            lbl_desc.setStyleSheet("color: #64748B; border: none; background: transparent;")
            lbl_desc.setWordWrap(True)
            info_layout.addWidget(lbl_desc)
            
        layout.addLayout(info_layout, stretch=5)
        
        # Formattazione e gestione del prezzo
        prezzo_str = f"€ {prezzo}" if prezzo and prezzo != "0" else "N/D"
        
        font_prezzo = QFont(FONT_FORM)
        font_prezzo.setBold(True)
        
        lbl_prezzo = QLabel(prezzo_str)
        lbl_prezzo.setAlignment(Qt.AlignCenter)
        lbl_prezzo.setFont(font_prezzo) 
        # Badge verde elegante per il prezzo
        lbl_prezzo.setStyleSheet("""
            color: #15803D;
            background-color: #F0FDF4;
            border-radius: 6px;
            padding: 8px 14px;
            border: 1px solid #BBF7D0;
        """)
        layout.addWidget(lbl_prezzo, stretch=1)


class ListinoProdottiApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Catalogo Prodotti")
        self.resize(1050, 750)
        
        self.tutti_i_prodotti = []
        self.init_ui()
        self.carica_da_database()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(32, 32, 32, 32)
        main_layout.setSpacing(20)
        
        # Header Section
        header_container = QWidget()
        header_layout = QVBoxLayout(header_container)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(6)
        
        title = QLabel("Catalogo Prodotti da Tabelle")
        title.setFont(FONT_TITLE)
        title.setStyleSheet("color: #0F172A;")
        
        header_layout.addWidget(title)
        main_layout.addWidget(header_container)
        
        # Azioni (Pulsante e Ricerca)
        actions_layout = QVBoxLayout()
        actions_layout.setSpacing(12)
        
        self.btn_upload = QPushButton("📂 Seleziona e Carica Listino")
        self.btn_upload.setStyleSheet(STYLE_BTN_UPLOAD)
        self.btn_upload.setFont(FONT_FORM)
        self.btn_upload.setCursor(Qt.PointingHandCursor)
        self.btn_upload.clicked.connect(self.carica_file)
        actions_layout.addWidget(self.btn_upload)
        
        self.search_box = QLineEdit()
        self.search_box.setStyleSheet(STYLE_LINE_EDIT)
        self.search_box.setFont(FONT_INPUT)
        self.search_box.setPlaceholderText("🔍 Cerca prodotto per nome o descrizione...")
        self.search_box.textChanged.connect(self.filtra_prodotti)
        self.search_box.setEnabled(False)
        actions_layout.addWidget(self.search_box)
        
        main_layout.addLayout(actions_layout)
        
        # Scroll Area per la Griglia delle Card
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        # Blocca rigorosamente lo scroll orizzontale impedendone la comparsa
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical {
                border: none; background: #F1F5F9; width: 8px; border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #CBD5E1; border-radius: 4px;
            }
        """)
        
        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        
        # Sostituito QVBoxLayout con QGridLayout per disporre le card affiancate
        self.cards_layout = QGridLayout(self.scroll_content)
        self.cards_layout.setSpacing(16)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        
        self.mostra_stato_vuoto("Nessun file caricato", "Clicca sul pulsante sopra per importare il tuo listino")
        
        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)

    def get_db_connection(self):
        return mysql.connector.connect(
            host=os.getenv("HOST", "localhost"),
            user=os.getenv("USER", "root"),
            password=os.getenv("PASSWORD_ROOT", ""),
            database=os.getenv("DATABASE", "")
        )

    def carica_da_database(self):
        table_name = "listino"
        try:
            db = self.get_db_connection()
            cursor = db.cursor()
            cursor.execute(f"SELECT titolo, prezzo, descrizione FROM `{table_name}`;")
            risultati = cursor.fetchall()
            cursor.close()
            db.close()
            
            if risultati:
                self.tutti_i_prodotti = [(r[0], r[1], r[2]) for r in risultati]
                self.search_box.setEnabled(True)
                self.aggiorna_lista_card(self.tutti_i_prodotti)
        except Exception as e:
            print(f"Nota: Impossibile caricare dal database all'avvio ({e})")

    def salva_su_db_con_sovrascrittura(self, prodotti):
        table_name = "listino"
        try:
            db = self.get_db_connection()
            cursor = db.cursor()
            cursor.execute(f"TRUNCATE TABLE `{table_name}`;")
            sql_insert = f"INSERT INTO `{table_name}` (titolo, prezzo, descrizione) VALUES (%s, %s, %s)"
            cursor.executemany(sql_insert, prodotti)
            db.commit()
            cursor.close()
            db.close()
        except Exception as e:
            QMessageBox.critical(self, "Errore Database", f"Errore durante il salvataggio su MySQL:\n{str(e)}")

    def mostra_stato_vuoto(self, titolo_testo, sottotitolo_testo):
        self.pulisci_layout_card()
        
        self.empty_container = QWidget()
        empty_layout = QVBoxLayout(self.empty_container)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        
        lbl_empty_icon = QLabel("📊")
        lbl_empty_icon.setStyleSheet("font-size: 36px; border: none;")
        lbl_empty_icon.setAlignment(Qt.AlignCenter)
        
        lbl_empty_text = QLabel(titolo_testo)
        lbl_empty_text.setFont(FONT_FORM)
        lbl_empty_text.setStyleSheet("color: #475569; border: none;")
        lbl_empty_text.setAlignment(Qt.AlignCenter)
        
        lbl_empty_sub = QLabel(sottotitolo_testo)
        lbl_empty_sub.setFont(FONT_SERVIZI)
        lbl_empty_sub.setStyleSheet("color: #94A3B8; border: none;")
        lbl_empty_sub.setAlignment(Qt.AlignCenter)
        
        empty_layout.addWidget(lbl_empty_icon)
        empty_layout.addWidget(lbl_empty_text)
        empty_layout.addWidget(lbl_empty_sub)
        
        self.cards_layout.addWidget(self.empty_container, 0, 0)

    def pulisci_layout_card(self):
        while self.cards_layout.count() > 0:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def carica_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Apri file listino", "", 
            "Tutti i file supportati (*.xlsx *.docx *.pdf *.json *.csv)"
        )
        if not file_name:
            return
            
        try:
            prodotti = self.estrai_solo_da_tabelle(file_name)
            if not prodotti:
                QMessageBox.warning(self, "Attenzione", "Nessun dato valido trovato nelle tabelle del file.")
                return
            
            self.salva_su_db_con_sovrascrittura(prodotti)
            self.tutti_i_prodotti = prodotti
            self.search_box.setEnabled(True)
            self.search_box.clear()
            self.aggiorna_lista_card(self.tutti_i_prodotti)
            
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Errore durante l'elaborazione:\n{str(e)}")

    def filtra_prodotti(self, testo_ricerca):
        testo_ricerca = testo_ricerca.strip().lower()
        if not testo_ricerca:
            self.aggiorna_lista_card(self.tutti_i_prodotti)
            return
            
        filtrati = [p for p in self.tutti_i_prodotti if testo_ricerca in p[0].lower() or testo_ricerca in p[2].lower()]
        if not filtrati:
            self.mostra_stato_vuoto("Nessun risultato trovato", f"Nessun prodotto corrisponde a \"{testo_ricerca}\"")
        else:
            self.aggiorna_lista_card(filtrati)

    def estrai_solo_da_tabelle(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()
        righe_tabella = []
        
        if ext == '.xlsx':
            wb = openpyxl.load_workbook(file_path, data_only=True)
            sheet = wb.active
            for i, row in enumerate(sheet.iter_rows(values_only=True)):
                if i == 0: continue
                valori = [str(c).strip() for c in row if c is not None and str(c).strip() != ""]
                if valori: righe_tabella.append(valori)
                    
        elif ext == '.docx':
            doc = docx.Document(file_path)
            for table in doc.tables:
                for i, row in enumerate(table.rows):
                    if i == 0: continue
                    valori = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if valori: righe_tabella.append(valori)
                        
        elif ext == '.pdf':
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    for tabella in page.extract_tables():
                        for i, row in enumerate(tabella):
                            if i == 0: continue
                            valori = [str(cell).strip() for cell in row if cell is not None and str(cell).strip() != ""]
                            if valori: righe_tabella.append(valori)
                                
        elif ext == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                content = json.load(f)
                items = content if isinstance(content, list) else content.get('prodotti', [])
                for item in items:
                    if isinstance(item, dict):
                        valori = [str(v) for v in item.values() if v is not None and str(v).strip() != ""]
                        if valori: righe_tabella.append(valori)
                            
        elif ext == '.csv':
            with open(file_path, mode='r', encoding='utf-8') as f:
                for i, row in enumerate(csv.reader(f)):
                    if i == 0: continue
                    valori = [c.strip() for c in row if c.strip()]
                    if valori: righe_tabella.append(valori)

        prodotti_strutturati = []
        pattern_prezzo = re.compile(r'(?:€\s*)?(\d+[\.,]\d{2})(?:\s*€)?')

        for riga in righe_tabella:
            colonne_utili = [c for c in riga if c]
            if not colonne_utili: continue

            titolo, prezzo, descrizione = "", "", ""
            idx_prezzo = -1
            for i, col in enumerate(colonne_utili):
                if pattern_prezzo.search(col):
                    idx_prezzo = i
                    break

            if idx_prezzo != -1:
                m = pattern_prezzo.search(colonne_utili[idx_prezzo])
                if m: prezzo = m.group(1).replace('.', ',')
                colonne_senza_prezzo = [c for i, c in enumerate(colonne_utili) if i != idx_prezzo]
                if len(colonne_senza_prezzo) >= 2:
                    titolo = colonne_senza_prezzo[0]
                    descrizione = " - ".join(colonne_senza_prezzo[1:])
                elif len(colonne_senza_prezzo) == 1:
                    titolo = colonne_senza_prezzo[0]
            else:
                if len(colonne_utili) >= 3:
                    titolo, descrizione, prezzo = colonne_utili[0], colonne_utili[1], colonne_utili[2]
                elif len(colonne_utili) == 2:
                    titolo, descrizione = colonne_utili[0], colonne_utili[1]
                else:
                    titolo = colonne_utili[0]

            if prezzo:
                prezzo = pattern_prezzo.sub(r'\1', prezzo).replace('.', ',')

            if titolo:
                prodotti_strutturati.append((titolo, prezzo, descrizione))

        return prodotti_strutturati

    def aggiorna_lista_card(self, prodotti):
        self.pulisci_layout_card()
        
        if not prodotti:
            return

        # Larghezza disponibile all'interno dell'area visibile (sottraendo eventuale margine o scroll verticale)
        larghezza_disponibile = self.scroll_area.viewport().width()
        
        # Aumentato a 460px per evitare calcoli al limite che causavano lo sforamento orizzontale
        larghezza_minima_card = 460 
        
        num_colonne = larghezza_disponibile // larghezza_minima_card
        if num_colonne < 1:
            num_colonne = 1
            
        for index, (titolo, prezzo, desc) in enumerate(prodotti):
            card = ProductCard(titolo, prezzo, desc)
            
            # Imposta la card in modo che occupi lo spazio uniformemente e non superi i limiti
            card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            
            row = index // num_colonne
            col = index % num_colonne
            
            self.cards_layout.addWidget(card, row, col)
            
        # Distribuisce le colonne in modo uniforme per occupare esattamente lo spazio orizzontale senza sforare
        for col_idx in range(num_colonne):
            self.cards_layout.setColumnStretch(col_idx, 1)
            
        # Spinge le card in alto se non riempiono l'intera altezza
        self.cards_layout.setRowStretch(self.cards_layout.rowCount(), 1)

    def resizeEvent(self, event):
        """Ridispone la griglia in modo responsive quando la finestra viene ridimensionata"""
        super().resizeEvent(event)
        if hasattr(self, 'tutti_i_prodotti') and self.tutti_i_prodotti:
            testo_attuale = self.search_box.text().strip().lower()
            if testo_attuale:
                filtrati = [p for p in self.tutti_i_prodotti if testo_attuale in p[0].lower() or testo_attuale in p[2].lower()]
                self.aggiorna_lista_card(filtrati)
            else:
                self.aggiorna_lista_card(self.tutti_i_prodotti)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ListinoProdottiApp()
    window.show()
    sys.exit(app.exec())