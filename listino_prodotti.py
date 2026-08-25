import sys
import os
import json
import csv
import re
import pdfplumber
import docx
import openpyxl
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QScrollArea, QFrame, QMessageBox, QLineEdit
)
from PySide6.QtCore import Qt

# Stile grafico ultra-moderno, pulito e professionale (stile Enterprise SaaS)
STYLE_SHEET = """
QMainWindow {
    background-color: #F8FAFC;
}
QPushButton#UploadBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border-radius: 8px;
    padding: 12px 24px;
    font-size: 14px;
    font-weight: 600;
    border: none;
}
QPushButton#UploadBtn:hover {
    background-color: #1D4ED8;
}
QPushButton#UploadBtn:pressed {
    background-color: #1E40AF;
}
QLineEdit#SearchBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 14px;
    color: #0F172A;
}
QLineEdit#SearchBox:focus {
    border: 1px solid #2563EB;
}
QLabel#TitleLabel {
    font-size: 24px;
    font-weight: 700;
    color: #0F172A;
    letter-spacing: -0.5px;
}
QLabel#SubtitleLabel {
    font-size: 14px;
    color: #64748B;
}
"""

class ProductCard(QFrame):
    """Card dinamica per il singolo prodotto estratto dalla tabella"""
    def __init__(self, titolo, prezzo, descrizione=""):
        super().__init__()
        self.setObjectName("ProductCard")
        self.setStyleSheet("""
            QFrame#ProductCard {
                background-color: #FFFFFF;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
            }
            QFrame#ProductCard:hover {
                border: 1px solid #CBD5E1;
                background-color: #FFFFFF;
            }
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(16)
        
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        
        lbl_titolo = QLabel(titolo)
        lbl_titolo.setStyleSheet("font-size: 15px; font-weight: 600; color: #0F172A; border: none;")
        info_layout.addWidget(lbl_titolo)
        
        if descrizione and descrizione.strip() and descrizione != titolo:
            lbl_desc = QLabel(descrizione)
            lbl_desc.setStyleSheet("font-size: 13px; color: #64748B; border: none; line-height: 1.4;")
            lbl_desc.setWordWrap(True)
            info_layout.addWidget(lbl_desc)
            
        layout.addLayout(info_layout, stretch=5)
        
        prezzo_str = f"€ {prezzo}" if prezzo and prezzo != "0" else "N/D"
        lbl_prezzo = QLabel(prezzo_str)
        lbl_prezzo.setAlignment(Qt.AlignCenter)
        lbl_prezzo.setStyleSheet("""
            font-size: 14px;
            font-weight: 700;
            color: #16A34A;
            background-color: #DCFCE7;
            border-radius: 6px;
            padding: 8px 14px;
            border: 1px solid #BBF7D0;
        """)
        layout.addWidget(lbl_prezzo, stretch=1)


class ListinoProdottiApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Catalogo Prodotti")
        self.resize(950, 750)
        self.setStyleSheet(STYLE_SHEET)
        
        # Memorizza tutti i prodotti caricati per consentire il filtraggio
        self.tutti_i_prodotti = []
        
        self.init_ui()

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
        title.setObjectName("TitleLabel")
        
        subtitle = QLabel("Importa un documento e cerca rapidamente tra i prodotti estratti.")
        subtitle.setObjectName("SubtitleLabel")
        
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        main_layout.addWidget(header_container)
        
        # Contenitore Azioni (Pulsante e Barra di Ricerca in colonna)
        actions_layout = QVBoxLayout()
        actions_layout.setSpacing(12)
        
        self.btn_upload = QPushButton("📂 Seleziona e Carica File")
        self.btn_upload.setObjectName("UploadBtn")
        self.btn_upload.setCursor(Qt.PointingHandCursor)
        self.btn_upload.clicked.connect(self.carica_file)
        actions_layout.addWidget(self.btn_upload)
        
        self.search_box = QLineEdit()
        self.search_box.setObjectName("SearchBox")
        self.search_box.setPlaceholderText("🔍 Cerca prodotto per nome o descrizione...")
        self.search_box.textChanged.connect(self.filtra_prodotti)
        self.search_box.setEnabled(False)  # Disabilitata finché non c'è un file caricato
        actions_layout.addWidget(self.search_box)
        
        main_layout.addLayout(actions_layout)
        
        # Scroll Area per le Card
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("""
            QScrollArea { 
                border: none; 
                background: transparent; 
            }
            QScrollBar:vertical {
                border: none;
                background: #F1F5F9;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #CBD5E1;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #94A3B8;
            }
        """)
        
        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.scroll_content)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        
        # Mostra lo stato iniziale vuoto
        self.mostra_stato_vuoto("Nessun file caricato", "Clicca sul pulsante sopra per importare il tuo listino")
        
        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)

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
        lbl_empty_text.setStyleSheet("font-size: 16px; font-weight: 600; color: #475569; border: none;")
        lbl_empty_text.setAlignment(Qt.AlignCenter)
        
        lbl_empty_sub = QLabel(sottotitolo_testo)
        lbl_empty_sub.setStyleSheet("font-size: 13px; color: #94A3B8; border: none;")
        lbl_empty_sub.setAlignment(Qt.AlignCenter)
        
        empty_layout.addWidget(lbl_empty_icon)
        empty_layout.addWidget(lbl_empty_text)
        empty_layout.addWidget(lbl_empty_sub)
        
        self.cards_layout.addWidget(self.empty_container)
        self.cards_layout.addStretch()

    def pulisci_layout_card(self):
        while self.cards_layout.count() > 0:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def carica_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Apri file listino", "", 
            "Tutti i file supportati (*.xlsx *.docx *.pdf *.json *.csv);;File Excel (*.xlsx);;File Word (*.docx);;File PDF (*.pdf);;File JSON (*.json);;File CSV (*.csv)"
        )
        
        if not file_name:
            return
            
        try:
            prodotti = self.estrai_solo_da_tabelle(file_name)
            if not prodotti:
                QMessageBox.warning(self, "Attenzione", "Nessun dato valido trovato nelle tabelle del file.")
                return
            
            self.tutti_i_prodotti = prodotti
            self.search_box.setEnabled(True)
            self.search_box.clear()
            self.aggiorna_lista_card(self.tutti_i_prodotti)
            
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Errore durante l'elaborazione del file:\n{str(e)}")

    def filtra_prodotti(self, testo_ricerca):
        testo_ricerca = testo_ricerca.strip().lower()
        
        if not testo_ricerca:
            self.aggiorna_lista_card(self.tutti_i_prodotti)
            return
            
        filtrati = []
        for titolo, prezzo, desc in self.tutti_i_prodotti:
            if testo_ricerca in titolo.lower() or testo_ricerca in desc.lower():
                filtrati.append((titolo, prezzo, desc))
                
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
                if i == 0: 
                    continue
                valori = [str(c).strip() for c in row if c is not None and str(c).strip() != ""]
                if valori:
                    righe_tabella.append(valori)
                    
        elif ext == '.docx':
            doc = docx.Document(file_path)
            for table in doc.tables:
                for i, row in enumerate(table.rows):
                    if i == 0: 
                        continue
                    valori = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if valori:
                        righe_tabella.append(valori)
                        
        elif ext == '.pdf':
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    tabelle = page.extract_tables()
                    for tabella in tabelle:
                        for i, row in enumerate(tabella):
                            if i == 0: 
                                continue
                            valori = [str(cell).strip() for cell in row if cell is not None and str(cell).strip() != ""]
                            if valori:
                                righe_tabella.append(valori)
                                
        elif ext == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                content = json.load(f)
                items = content if isinstance(content, list) else content.get('prodotti', content.get('items', []))
                for i, item in enumerate(items):
                    if isinstance(item, dict):
                        valori = [str(v) for v in item.values() if v is not None and str(v).strip() != ""]
                        if valori:
                            righe_tabella.append(valori)
                            
        elif ext == '.csv':
            with open(file_path, mode='r', encoding='utf-8') as f:
                reader = csv.reader(f)
                for i, row in enumerate(reader):
                    if i == 0: 
                        continue
                    valori = [c.strip() for c in row if c.strip()]
                    if valori:
                        righe_tabella.append(valori)

        prodotti_strutturati = []
        pattern_prezzo = re.compile(r'(?:€\s*)?(\d+[\.,]\d{2})(?:\s*€)?')
        parole_intestazione = ['prodotto', 'articolo', 'descrizione', 'prezzo', 'costo', 'codice', 'nome', 'quantità', 'valore', 'categoria']

        for riga in righe_tabella:
            colonne_utili = [c for c in riga if c]
            if not colonne_utili:
                continue

            riga_unita_lower = " ".join(colonne_utili).lower()
            is_header = any(riga_unita_lower.startswith(h) or riga_unita_lower == h for h in parole_intestazione)
            if is_header and not pattern_prezzo.search(riga_unita_lower):
                continue

            titolo = ""
            prezzo = ""
            descrizione = ""
            
            idx_prezzo = -1
            for i, col in enumerate(colonne_utili):
                if pattern_prezzo.search(col):
                    idx_prezzo = i
                    break

            if idx_prezzo != -1:
                m = pattern_prezzo.search(colonne_utili[idx_prezzo])
                if m:
                    prezzo = m.group(1).replace('.', ',')
                
                colonne_senza_prezzo = [c for i, c in enumerate(colonne_utili) if i != idx_prezzo]
                
                if len(colonne_senza_prezzo) >= 2:
                    titolo = colonne_senza_prezzo[0]
                    descrizione = " - ".join(colonne_senza_prezzo[1:])
                elif len(colonne_senza_prezzo) == 1:
                    titolo = colonne_senza_prezzo[0]
            else:
                if len(colonne_utili) >= 3:
                    titolo = colonne_utili[0]
                    descrizione = colonne_utili[1]
                    prezzo = colonne_utili[2]
                elif len(colonne_utili) == 2:
                    titolo = colonne_utili[0]
                    descrizione = colonne_utili[1]
                else:
                    titolo = colonne_utili[0]

            prezzo = pattern_prezzo.sub(r'\1', prezzo).replace('.', ',') if prezzo else ""

            if titolo:
                prodotti_strutturati.append((titolo, prezzo, descrizione))

        return prodotti_strutturati

    def aggiorna_lista_card(self, prodotti):
        self.pulisci_layout_card()
                
        for titolo, prezzo, desc in prodotti:
            card = ProductCard(titolo, prezzo, desc)
            self.cards_layout.addWidget(card)
            
        self.cards_layout.addStretch()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ListinoProdottiApp()
    window.show()
    sys.exit(app.exec())