from PySide6.QtGui import QFont

# ==============================================================================
# FONT DEFINITIONS
# ==============================================================================
FONT_TITLE = QFont("Segoe UI", 18)
FONT_TITLE.setWeight(QFont.Weight.Bold)

FONT_HEADER_CAL = QFont("Segoe UI", 16)
FONT_HEADER_CAL.setWeight(QFont.Weight.Bold)

FONT_DAY_NUMBER = QFont("Segoe UI", 18)
FONT_DAY_NUMBER.setWeight(QFont.Weight.Bold)

FONT_DAY_NAME = QFont("Segoe UI", 12)
FONT_DAY_NAME.setWeight(QFont.Weight.Bold)

FONT_FORM = QFont("Segoe UI", 12)
FONT_FORM.setWeight(QFont.Weight.Bold)

FONT_INPUT = QFont("Segoe UI", 12)
FONT_SERVIZI = QFont("Segoe UI", 12)


COLOR_ACCENT = "#000000"
COLOR_BORDER = "#dfe6e9"

STYLE_LINE_EDIT = """
    QLineEdit {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
        padding: 10px 14px;
        color: #0F172A;
    }
    QLineEdit:focus {
        border: 1px solid #2563EB;
        background-color: #F8FAFC;
    }
    QLineEdit:disabled {
        background-color: #F1F5F9;
        color: #94A3B8;
    }
"""

STYLE_BTN_UPLOAD = """
    QPushButton {
        background-color: #2563EB;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 12px 20px;
        font-weight: bold;
    }
    QPushButton:hover {
        background-color: #1D4ED8;
    }
    QPushButton:pressed {
        background-color: #1E40AF;
    }
"""

STYLE_CONTAINER_DETTAGLIO = """
    QFrame#ProductCard {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
    }
"""

# Template HTML per l'intestazione e la cronologia delle note
HTML_INTESTAZIONE_PAZIENTE = "📂 Paziente: <span style='color: {color};'>{nome}</span>"

HTML_NOTA_ELEMENTO = (
    "<div style='margin-bottom: 10px;'>"
    "📅 <b>{data}</b><br>"
    "<span style='margin-left: 15px; display: block;'>{testo}</span>"
    "</div>"
    "<hr style='border: 0; border-top: 1px solid {border_color}; margin: 6px 0;'>"
)

HTML_NESSUNA_NOTA = "<i>Nessuna nota o storico registrato per questo cliente.</i>"

# --- STILE PULSANTE AGGIUNGI NOTA (+) ---
STYLE_BTN_AGGIUNGI_NOTA = """
    QPushButton {
        background-color: #FFFFFF;
        color: #000000;
        font-weight: bold;
        font-size: 32px; 
        border-radius: 25px; 
        border: 2px solid #DCDCDC;
    }
    QPushButton:hover {
        background-color: #3498db;
        color: #FFFFFF;
        border: 2px solid #3498db;
    }
    QPushButton:pressed {
        background-color: #2980b9;
        color: #FFFFFF;
        border: 2px solid #2980b9;
    }
    QPushButton:disabled {
        background-color: #F5F5F5;
        color: #CCCCCC;
        border: 2px solid #EAEAEA;
    }
"""

# --- STILE PULSANTE SALVA (DIALOGO NOTA) ---
STYLE_BTN_SALVA = f"""
    QPushButton {{
        background-color: #3498db;
        color: white;
        font-weight: bold;
        border-radius: 4px;
        padding: 6px 14px;
        border: none;
    }}
    QPushButton:hover {{
        background-color: #2980b9;
    }}
    QPushButton:pressed {{
        background-color: #1f618d;
    }}
"""
STYLE_BTN_CONFERMA = """
    QPushButton {
        background-color: #2563eb;
        color: white;
        font-weight: bold;
        border-radius: 8px;
        padding: 10px;
        font-size: 13px;
        border: none;
    }
    QPushButton:hover {
        background-color: #1d4ed8;
    }
"""
# --- STILE PULSANTE ANNULLA (DIALOGO NOTA) ---
STYLE_BTN_ANNULLA = """
    QPushButton {
        background-color: #e74c3c;
        color: white;
        font-weight: bold;
        border-radius: 8px;
        padding: 10px;
        border: none;
    }
    QPushButton:hover {
        background-color: #c0392b;
    }
    QPushButton:pressed {
        background-color: #962d22;
    }
"""

# --- Stile per la Barra delle Schede (QTabWidget / QTabBar) ---
TAB_WIDGET_STYLE = """
    /* Bordo del contenitore centrale delle schede */
    QTabWidget::pane {
        border: 1px solid #e0e0e0;
        background-color: #ffffff;
    }

    /* Scheda NON selezionata (Grigio chiaro, testo grigio scuro) */
    QTabBar::tab {
        background-color: #e9ecef;
        color: #495057;
        padding: 10px 20px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 2px;
        border: 1px solid #dee2e6;
        border-bottom: none;
    }

    /* Scheda al passaggio del mouse (Hover - Testo NERO) */
    QTabBar::tab:hover {
        background-color: #dee2e6;
        color: #000000; /* Testo nero al passaggio del mouse */
    }

    /* Scheda SELEZIONATA (Sfondo bianco, Testo NERO) */
    QTabBar::tab:selected {
        background-color: #ffffff;
        color: #000000; /* Testo nero quando la scheda è attiva */
        font-weight: bold;
        border: 1px solid #e0e0e0;
        border-bottom: 3px solid #dc3545; /* Mantiene la barra d'evidenziazione rossa */
    }
"""
# --- Stile Tabella (Sfondo selezioni in Celestino Chiaro) ---
TABELLA_STYLE = """
    QTableWidget {
        background-color: #ffffff;
        gridline-color: #e0e0e0;
        selection-background-color: #e2f0fe; /* Celestino chiaro per la riga selezionata */
        selection-color: #000000;            /* Testo nero sulla selezione */
    }

    /* Effetto passaggio del mouse (Hover) sulle righe della tabella */
    QTableWidget::item:hover {
        background-color: #f0f7ff;            /* Celestino ancora più tenue al sorvolo */
        color: #000000;
    }

    /* Stato selezionato dell'elemento */
    QTableWidget::item:selected {
        background-color: #e2f0fe;            /* Celestino chiaro fisso */
        color: #000000;                     /* Testo nero per una perfetta leggibilità */
    }
"""

# Container del Calendario
SETTIMANA_WIDGET_STYLE = """
    QFrame { 
        background-color: #ffffff; 
        border-radius: 12px; 
        border: 1px solid #e0e0e0; 
    }
"""

# Label Mese/Anno in alto al calendario
LBL_MESE_ANNO_STYLE = "color: #dc3545; border: none; font-size: 18px; font-weight: bold;"

# Bottone "Tutti gli appuntamenti"
BTN_RESET_FILTRO_STYLE = """
    QPushButton {
        background-color: #6c757d; 
        color: white; 
        border-radius: 4px; 
        padding: 6px 12px;
        font-size: 13px;
        border: none;
    }
    QPushButton:hover {
        background-color: #5c636a;
    }
    QPushButton:pressed {
        background-color: #464c52;
    }
"""

# Bottone Salva Appuntamento
BTN_SALVA_STYLE = """
    QPushButton {
        background-color: #0d6efd; 
        color: white; 
        padding: 10px; 
        font-weight: bold; 
        font-size: 14px;
        border-radius: 4px;
        border: none;
    }
    QPushButton:hover { 
        background-color: #0b5ed7; 
    }
    QPushButton:pressed {
        background-color: #0a58ca;
    }
"""

# Bottone Modifica Appuntamento
BTN_MODIFICA_STYLE = """
    QPushButton {
        background-color: #0d6efd; 
        color: white; 
        padding: 8px; 
        font-weight: bold; 
        font-size: 14px;
        border-radius: 4px;
        border: none;
    }
    QPushButton:hover { 
        background-color: #0b5ed7; 
    }
    QPushButton:pressed {
        background-color: #0a58ca;
    }
"""

# Bottone Elimina Appuntamento
BTN_ELIMINA_STYLE = """
    QPushButton {
        background-color: #dc3545; 
        color: white; 
        padding: 8px; 
        font-weight: bold; 
        font-size: 14px;
        border-radius: 4px;
        border: none;
    }
    QPushButton:hover { 
        background-color: #bb2d3b; 
    }
    QPushButton:pressed {
        background-color: #b02a37;
    }
    
"""
BTN_MESSAGGIO_STYLE = """
    QPushButton {
        background-color: #28a745; 
        color: white; 
        padding: 8px; 
        font-weight: bold; 
        font-size: 14px;
        border-radius: 4px;
        border: none;
    }
    QPushButton:hover { 
        background-color: #198754; 
    }
    QPushButton:pressed {
        background-color: #198754;
    }
    
"""

# Bottone Connetti Drive
BTN_DRIVE_STYLE = """
    QPushButton {
        background-color: #198754; 
        color: white; 
        padding: 10px; 
        font-weight: bold;
        font-size: 14px;
        border-radius: 4px;
        border: none;
    }
    QPushButton:hover {
        background-color: #157347;
    }
    QPushButton:pressed {
        background-color: #146c43;
    }
"""

# Frecce Navigazione Settimana (◀ / ▶)
NAV_BTN_STYLE = """
    QPushButton {
        background-color: rgba(220, 53, 69, 0.12);
        color: #dc3545;
        font-weight: bold;
        font-size: 18px;
        border-radius: 16px;
        border: none;
    }
    QPushButton:hover {
        background-color: rgba(220, 53, 69, 0.25);
    }
    QPushButton:pressed {
        background-color: rgba(220, 53, 69, 0.35);
    }
"""

# Pulsanti Giorno Settimana - SELEZIONATO
DAY_BTN_SELECTED_STYLE = """
    QPushButton {
        background-color: rgba(220, 53, 69, 0.25);
        border-radius: 16px;
        border: none;
    }
"""
DAY_TEXT_SELECTED_STYLE = "color: #dc3545; background: transparent; border: none; font-weight: bold;"

# Pulsanti Giorno Settimana - NON SELEZIONATO
DAY_BTN_NORMAL_STYLE = """
    QPushButton {
        background-color: rgba(220, 53, 69, 0.12);
        border-radius: 16px;
        border: none;
    }
    QPushButton:hover {
        background-color: rgba(220, 53, 69, 0.20);
    }
"""
# --- Stile Calendario Popup (QDateEdit) ---
CALENDAR_POPUP_STYLE = """
    QCalendarWidget QWidget {
        font-size: 14px;
    }
    QCalendarWidget QAbstractItemView {
        font-size: 14px;
        selection-background-color: #0d6efd;
        selection-color: #ffffff;
    }
    QCalendarWidget QToolButton {
        font-size: 14px;
        icon-size: 24px 24px;
    }
    /* Rimuove la freccia/triangolino dal menu del mese e dell'anno */
    QCalendarWidget QToolButton::menu-indicator {
        image: none;
        width: 0px;
    }

    /* --- STILE MENU TENDINA ANNO (UGUALE AL MESE) --- */
    QMenu.AnnoMenu {
        background-color: #f0f0f0;
        border: 1px solid #cccccc;
        border-radius: 6px;
        padding: 4px;
    }
    QMenu.AnnoMenu QListWidget {
        background: transparent;
        border: none;
        font-size: 14px;
        outline: none;
    }
    QMenu.AnnoMenu QListWidget::item {
        padding: 4px 12px;
        color: #000000;
        border-radius: 4px;
    }
    /* Sfondo grigio chiaro al passaggio del mouse */
    QMenu.AnnoMenu QListWidget::item:hover {
        background-color: #e0e0e0;
        color: #000000;
    }
    /* Sfondo grigio chiaro per l'elemento selezionato */
    QMenu.AnnoMenu QListWidget::item:selected {
        background-color: #d6d6d6;
        color: #000000;
    }
"""

STYLE_LINE_EDIT = """
    QLineEdit {
        background-color: #ffffff;
        border: 1px solid #ced4da;
        border-radius: 4px;
        padding: 4px 8px;
        color: #2c3e50;
    }
    QLineEdit:focus {
        border: 1px solid #3498db;
    }
"""

STYLE_SPLITTER = """
    QSplitter::handle {
        background-color: transparent;
        width: 0px;
    }
"""

STYLE_TABLE_PAZIENTI = """
    QTableWidget { 
        border: 1px solid #ced4da; 
        border-radius: 4px; 
        background-color: #ffffff; 
        gridline-color: #f1f2f6;
        outline: none;
    }
    QTableWidget::item {
        padding: 6px;
        border: none;
    }
    QTableWidget::item:selected {
        background-color: #d0e8ff;
        color: #2c3e50;
        border: none;
        outline: none;
    }
    QTableWidget::item:focus {
        background-color: #d0e8ff;
        color: #2c3e50;
        border: none;
        outline: none;
    }
    QHeaderView::section { 
        background-color: #f8f9fa; 
        padding: 6px; 
        border: none; 
        font-weight: bold; 
        color: #2c3e50;
        font-family: 'Segoe UI'; /* Assicurati che corrisponda al font usato per "Elenco Pazienti" */
    }
"""

STYLE_CONTAINER_DETTAGLIO = """
    QFrame { 
        background-color: #ffffff; 
        border: 1px solid #ced4da; 
        border-radius: 4px; 
        padding: 6px; 
    }
"""

STYLE_TEXT_EDIT_NOTA = """
    QTextEdit { 
        background-color: #f8f9fa; 
        border: none; 
        border-radius: 4px;
        padding: 8px; 
        color: #2f3640; 
    }
"""
# --- STILI PER DIALOGO SELEZIONE SERVIZI ---

STYLE_SERVIZIO_CARD_OFF = """
    QFrame {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
    }
    QFrame:hover {
        border: 1px solid #cbd5e1;
        background-color: #f8fafc;
    }
"""

STYLE_SERVIZIO_CARD_ON = """
    QFrame {
        background-color: #eff6ff;
        border: 2px solid #2563eb;
        border-radius: 10px;
    }
"""

STYLE_LABEL_NOME_SERVIZIO = """
    QLabel {
        font-weight: 600;
        color: #1e293b;
        background-color: transparent;
        border: none;
    }
"""

STYLE_LABEL_EURO = """
    QLabel {
        font-weight: 600;
        color: #64748b;
        background-color: transparent;
        border: none;
    }
"""

STYLE_INPUT_PREZZO = """
    QLineEdit {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        padding: 3px 6px;
        font-weight: 600;
        color: #0f172a;
    }
    QLineEdit:focus {
        border: 1px solid #2563eb;
        background-color: #ffffff;
    }
"""

STYLE_SCROLL_AREA_SERVIZI = """
    QScrollArea { border: none; background-color: transparent; }
    QScrollBar:vertical { background: #f1f5f9; width: 8px; border-radius: 4px; }
    QScrollBar::handle:vertical { background: #cbd5e1; border-radius: 4px; }
"""

STYLE_LABEL_CATEGORIA = "font-size: 12px; font-weight: bold; color: #64748b; margin-top: 4px;"
STYLE_LABEL_CATEGORIA_DONNA = "font-size: 12px; font-weight: bold; color: #64748b; margin-top: 12px;"
STYLE_HEADER_LABEL = "font-size: 16px; font-weight: bold; color: #0f172a;"

STYLE_RIGHT_FRAME = """
    QFrame {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
    }
"""

STYLE_RIEPILOGO_TITLE = "font-size: 15px; font-weight: bold; color: #0f172a; border: none; background: transparent;"

STYLE_LIST_RIEPILOGO = """
    QListWidget {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 6px;
        font-size: 13px;
        color: #334155;
    }
"""

STYLE_LABEL_TOTALE = """
    QLabel {
        font-size: 18px;
        font-weight: bold;
        color: #2563eb;
        background-color: transparent;
        border: none;
        margin-top: 6px;
    }
"""


STYLE_LABEL_TITOLO = "color: #2c3e50;"
STYLE_LABEL_ELENCO = "font-weight: bold; color: #495057;"
STYLE_LABEL_INTESTAZIONE = "font-weight: bold; color: #2c3e50;"

DAY_TEXT_NORMAL_STYLE = "color: #000000; background: transparent; border: none;"