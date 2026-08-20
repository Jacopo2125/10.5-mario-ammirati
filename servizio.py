from datetime import datetime, timedelta
import style
import db
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QColor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QScrollArea,
    QGridLayout,
    QListWidget,
    QListWidgetItem,
)
from style import FONT_FORM, FONT_SERVIZI


class ServizioCard(QFrame):
    """Card personalizzata interattiva ed elegante per i singoli servizi."""
    def __init__(self, nome_servizio, prezzo_default, callback_cambio):
        super().__init__()
        self.nome_servizio = nome_servizio
        self.callback_cambio = callback_cambio
        self._selezionato = False

        self.style_off = getattr(style, "STYLE_SERVIZIO_CARD_OFF", "")
        self.style_on = getattr(style, "STYLE_SERVIZIO_CARD_ON", "")
        
        self.setStyleSheet(self.style_off)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(55)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        self.lbl_nome = QLabel(nome_servizio)
        self.lbl_nome.setFont(FONT_SERVIZI)
        self.lbl_nome.setStyleSheet(getattr(style, "STYLE_LABEL_NOME_SERVIZIO", ""))
        
        prezzo_layout = QHBoxLayout()
        prezzo_layout.setSpacing(2)
        
        lbl_euro = QLabel("€")
        lbl_euro.setFont(FONT_SERVIZI)
        lbl_euro.setStyleSheet(getattr(style, "STYLE_LABEL_EURO", ""))
        
        self.txt_prezzo = QLineEdit(prezzo_default)
        self.txt_prezzo.setFont(FONT_SERVIZI)
        self.txt_prezzo.setFixedWidth(55)
        self.txt_prezzo.setAlignment(Qt.AlignRight)
        self.txt_prezzo.setStyleSheet(getattr(style, "STYLE_INPUT_PREZZO", ""))
        
        # Blocca la propagazione del click per permettere la modifica diretta del prezzo
        self.txt_prezzo.mousePressEvent = lambda e: (e.accept(), QLineEdit.mousePressEvent(self.txt_prezzo, e))

        prezzo_layout.addWidget(lbl_euro)
        prezzo_layout.addWidget(self.txt_prezzo)

        layout.addWidget(self.lbl_nome, 1)
        layout.addLayout(prezzo_layout)

    def isChecked(self):
        return self._selezionato

    def setChecked(self, stato: bool):
        self._selezionato = stato
        self.setStyleSheet(self.style_on if stato else self.style_off)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.setChecked(not self._selezionato)
            if self.callback_cambio:
                self.callback_cambio()
        super().mousePressEvent(event)


class DialogSelezioneServizi(QDialog):
    """Finestra di dialogo professionale, fissa e larga per la gestione listino e conto."""
    
    def __init__(self, prezzo_attuale_str="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gestione Servizi & Contabilizzazione")
        
        # Imposta una dimensione fissa più larga e spaziosa
        self.setFixedSize(1000, 750)
        
        self.totale_selezionato = 0.0
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # --- SINISTRA: LISTINO SERVIZI CON SCROLL (Più largo) ---
        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        header_label = QLabel("Listino Servizi")
        header_label.setStyleSheet(getattr(style, "STYLE_HEADER_LABEL", "font-size: 16px; font-weight: bold; color: #0f172a;"))
        left_layout.addWidget(header_label)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet(getattr(style, "STYLE_SCROLL_AREA_SERVIZI", ""))

        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 12, 0)
        scroll_layout.setSpacing(16)

        self.servizi_widgets = {}

        # Listino strutturato UOMO
        lbl_cat_uomo = QLabel("UOMO")
        lbl_cat_uomo.setStyleSheet(getattr(style, "STYLE_LABEL_CATEGORIA", ""))
        scroll_layout.addWidget(lbl_cat_uomo)

        grid_uomo = QGridLayout()
        grid_uomo.setSpacing(10)
        dati_uomo = [
            ("Taglio Bimbo", "17.00"),
            ("Taglio + Shampoo", "19.00"),
            ("Rasatura", "13.00"),
            ("Colore Demi", "13.00"),
            ("Stiraggio Da", "27.00"),
            ("Permanente Da", "27.00")
        ]
        for idx, (nome, prezzo) in enumerate(dati_uomo):
            card = ServizioCard(nome, prezzo, self.calcola_totale)
            card.txt_prezzo.textChanged.connect(self.calcola_totale)
            grid_uomo.addWidget(card, idx // 2, idx % 2)
            self.servizi_widgets[nome] = card
        scroll_layout.addLayout(grid_uomo)

        # Listino strutturato DONNA
        lbl_cat_donna = QLabel("DONNA")
        lbl_cat_donna.setStyleSheet(getattr(style, "STYLE_LABEL_CATEGORIA_DONNA", ""))
        scroll_layout.addWidget(lbl_cat_donna)

        grid_donna = QGridLayout()
        grid_donna.setSpacing(10)
        dati_donna = [
            ("Taglio", "23.00"),
            ("Piega Corta", "17.00"),
            ("Piega Media", "19.00"),
            ("Piega Lunga", "21.00"),
            ("Colore", "25.00"),
            ("Colore Totale", "30.00"),
            ("Colore Senza Ammoniaca", "30.00"),
            ("Meches A Partire Da", "50.00"),
            ("Sfumature", "50.00"),
            ("Tonalizzata", "13.00"),
            ("Ricostruzione", "25.00"),
            ("Permanente A Partire Da", "35.00"),
            ("Peeling", "13.00"),
            ("Laminazione", "13.00"),
            ("Colore Present Time", "50.00"),
            ("Tonalizzata Present Time", "25.00")
        ]
        for idx, (nome, prezzo) in enumerate(dati_donna):
            card = ServizioCard(nome, prezzo, self.calcola_totale)
            card.txt_prezzo.textChanged.connect(self.calcola_totale)
            grid_donna.addWidget(card, idx // 2, idx % 2)
            self.servizi_widgets[nome] = card
        scroll_layout.addLayout(grid_donna)

        scroll_area.setWidget(scroll_content)
        left_layout.addWidget(scroll_area)
        
        # Diamo più spazio proporzionale alla griglia dei servizi (es. fattore 7)
        main_layout.addWidget(left_container, 7)

        # --- DESTRA: RIEPILOGO STICKY & TOTALE ---
        right_frame = QFrame()
        right_frame.setStyleSheet(getattr(style, "STYLE_RIGHT_FRAME", ""))
        
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(12)

        lbl_riepilogo_title = QLabel("Riepilogo Conto")
        lbl_riepilogo_title.setStyleSheet(getattr(style, "STYLE_RIEPILOGO_TITLE", ""))
        right_layout.addWidget(lbl_riepilogo_title)

        self.lista_riepilogo = QListWidget()
        self.lista_riepilogo.setStyleSheet(getattr(style, "STYLE_LIST_RIEPILOGO", ""))
        right_layout.addWidget(self.lista_riepilogo)

        self.lbl_totale = QLabel("Totale: € 0.00")
        self.lbl_totale.setStyleSheet(getattr(style, "STYLE_LABEL_TOTALE", ""))
        right_layout.addWidget(self.lbl_totale)

        # Pulsanti Azione
        btn_conferma = QPushButton("Conferma Prezzo")
        btn_conferma.setCursor(Qt.PointingHandCursor)
        btn_conferma.setStyleSheet(getattr(style, "STYLE_BTN_CONFERMA", ""))
        btn_conferma.clicked.connect(self.accept)

        btn_annulla = QPushButton("Annulla")
        btn_annulla.setCursor(Qt.PointingHandCursor)
        btn_annulla.setStyleSheet(getattr(style, "STYLE_BTN_ANNULLA", ""))
        btn_annulla.clicked.connect(self.reject)

        right_layout.addWidget(btn_conferma)
        right_layout.addWidget(btn_annulla)

        # Spazio proporzionale per il pannello di destra (es. fattore 3)
        main_layout.addWidget(right_frame, 3)
        self.calcola_totale()

    def calcola_totale(self):
        totale = 0.0
        self.lista_riepilogo.clear()
        
        for nome, card in self.servizi_widgets.items():
            if card.isChecked():
                testo_prezzo = card.txt_prezzo.text().replace(',', '.').strip()
                try:
                    valore = float(testo_prezzo)
                    totale += valore
                    item = QListWidgetItem(f"• {nome}: € {valore:.2f}")
                    self.lista_riepilogo.addItem(item)
                except ValueError:
                    pass
                    
        self.totale_selezionato = totale
        self.lbl_totale.setText(f"Totale: € {totale:.2f}")

    def accetta_prezzo(self):
        self.accept()

    def get_prezzo_finale(self):
        return f"{self.totale_selezionato:.2f} €"