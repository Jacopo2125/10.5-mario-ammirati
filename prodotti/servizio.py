from datetime import datetime, timedelta
import json
import re
import unicodedata

from core import style
from core import db
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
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
    QSizePolicy,
)
from core.style import FONT_BUTTON, FONT_INPUT, FONT_SERVIZI


def _testo_ricerca(testo):
    """Minuscolo, senza accenti e senza punteggiatura."""
    testo = unicodedata.normalize("NFD", str(testo).casefold())
    testo = "".join(ch for ch in testo if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", testo).strip()


def _parole_ricerca(testo):
    return [parola for parola in _testo_ricerca(testo).split() if parola]


def _servizio_corrisponde(nome, chiave):
    """Ogni pezzo della ricerca deve aprire una parola, o le iniziali del servizio."""
    token = _parole_ricerca(chiave)
    if not token:
        return True
    parole = _parole_ricerca(nome)
    if not parole:
        return False
    iniziali = "".join(parola[0] for parola in parole)

    def token_ok(pezzo):
        for parola in parole:
            if parola.startswith(pezzo):
                return True
            if len(parola) > 1 and parola[1:].startswith(pezzo):
                return True
        return len(pezzo) >= 2 and iniziali.startswith(pezzo)

    return all(token_ok(pezzo) for pezzo in token)


def _punteggio_ricerca(nome, chiave):
    token = _parole_ricerca(chiave)
    parole = _parole_ricerca(nome)
    if not token or not parole:
        return 1
    query = " ".join(token)
    if " ".join(parole).startswith(query):
        return 0
    if any(parola.startswith(query) for parola in parole):
        return 1
    return 2


class ServizioCard(QFrame):
    """Card personalizzata interattiva ed elegante per i singoli servizi."""
    def __init__(self, nome_servizio, prezzo_default, callback_cambio):
        super().__init__()
        self.nome_servizio = nome_servizio
        self.callback_cambio = callback_cambio
        self._selezionato = False
        self._bloccata = False
        self.prezzo_listino = str(prezzo_default)
        self.prezzo_confermato = None
        self.setObjectName("ServizioCard")

        self.style_off = getattr(style, "STYLE_SERVIZIO_CARD_OFF", "")
        self.style_on = getattr(style, "STYLE_SERVIZIO_CARD_ON", "")
        
        self.setStyleSheet(self.style_off)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(52)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        font_servizio = QFont("Arial", 11)
        self.lbl_nome = QLabel(nome_servizio)
        self.lbl_nome.setFont(font_servizio)
        self.lbl_nome.setStyleSheet(getattr(style, "STYLE_LABEL_NOME_SERVIZIO", ""))
        
        prezzo_layout = QHBoxLayout()
        prezzo_layout.setSpacing(2)
        
        lbl_euro = QLabel("€")
        lbl_euro.setFont(font_servizio)
        lbl_euro.setStyleSheet(getattr(style, "STYLE_LABEL_EURO", ""))
        
        self.txt_prezzo = QLineEdit(prezzo_default)
        self.txt_prezzo.setFont(font_servizio)
        self.txt_prezzo.setFixedWidth(58)
        self.txt_prezzo.setAlignment(Qt.AlignRight)
        self.txt_prezzo.setStyleSheet(getattr(style, "STYLE_INPUT_PREZZO", ""))
        
        # Blocca la propagazione del click per permettere la modifica diretta del prezzo
        self.txt_prezzo.mousePressEvent = lambda e: (e.accept(), QLineEdit.mousePressEvent(self.txt_prezzo, e))
        self.txt_prezzo.returnPressed.connect(self._conferma_prezzo_invio)

        prezzo_layout.addWidget(lbl_euro)
        prezzo_layout.addWidget(self.txt_prezzo)

        layout.addWidget(self.lbl_nome, 1)
        layout.addLayout(prezzo_layout)

    def blocca(self):
        self._bloccata = True
        self.txt_prezzo.setReadOnly(True)
        self.txt_prezzo.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.ArrowCursor)

    def isChecked(self):
        return self._selezionato

    def setChecked(self, stato: bool):
        self._selezionato = stato
        if not stato:
            self.prezzo_confermato = None
        self.setStyleSheet(self.style_on if stato else self.style_off)

    def prezzo_per_conto(self):
        if self.prezzo_confermato is not None:
            return self.prezzo_confermato
        return self.txt_prezzo.text().strip()

    def _conferma_prezzo_invio(self):
        """Invio mette nel conto il prezzo scritto, poi il campo torna al listino."""
        testo = self.txt_prezzo.text().replace(",", ".").strip()
        try:
            valore = float(testo)
        except ValueError:
            self.txt_prezzo.setText(self.prezzo_listino)
            return
        self.prezzo_confermato = f"{valore:.2f}"
        if not self._selezionato:
            self.setChecked(True)
        if self.txt_prezzo.text() != self.prezzo_listino:
            self.txt_prezzo.setText(self.prezzo_listino)
        elif self.callback_cambio:
            self.callback_cambio()

    def mousePressEvent(self, event: QMouseEvent):
        if self._bloccata:
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            self.setChecked(not self._selezionato)
            if self.callback_cambio:
                self.callback_cambio()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self._bloccata:
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            self.setChecked(False)
            if self.callback_cambio:
                self.callback_cambio()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class DialogSelezioneServizi(QDialog):
    """Finestra di dialogo professionale, fissa e larga per la gestione listino e conto."""
    
    def __init__(self, prezzo_attuale_str="", parent=None, servizi_selezionati=None, sola_lettura=False):
        super().__init__(parent)
        self.sola_lettura = bool(sola_lettura)
        self.setWindowTitle("Prezzo" if self.sola_lettura else "Gestione Servizi & Contabilizzazione")
        
        # Imposta una dimensione fissa più larga e spaziosa
        self.setFixedSize(1180, 750)
        
        self.totale_selezionato = 0.0
        self._servizi_gia_scelti = _leggi_servizi_salvati(servizi_selezionati)
        self.init_ui()
        self._ripristina_servizi_scelti()
        if self.sola_lettura:
            self._blocca_campi()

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
        header_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #26221C;")
        left_layout.addWidget(header_label)

        search_layout = QHBoxLayout()
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(6)

        lbl_cerca = QLabel("🔍 Cerca:")
        lbl_cerca.setFont(FONT_INPUT)
        search_layout.addWidget(lbl_cerca)

        self.input_cerca = QLineEdit()
        self.input_cerca.setFont(FONT_INPUT)
        self.input_cerca.setPlaceholderText("Cerca con le prime lettere, es. pi o ta...")
        self.input_cerca.setStyleSheet(getattr(style, "STYLE_LINE_EDIT", ""))
        self.input_cerca.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.input_cerca.textChanged.connect(self.filtra_servizi)
        search_layout.addWidget(self.input_cerca)
        left_layout.addLayout(search_layout)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet(getattr(style, "STYLE_SCROLL_AREA_SERVIZI", ""))

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 12, 0)
        scroll_layout.setSpacing(10)
        scroll_layout.setAlignment(Qt.AlignTop)

        self.servizi_widgets = {}
        self._gruppi = []

        self._aggiungi_gruppo(
            scroll_layout,
            "UOMO",
            "STYLE_LABEL_CATEGORIA",
            [
                ("Taglio Bimbo", "17.00"),
                ("Taglio + Shampoo", "19.00"),
                ("Rasatura", "13.00"),
                ("Colore Demi", "13.00"),
                ("Stiraggio Da", "27.00"),
                ("Permanente Da", "27.00"),
            ],
        )
        self._aggiungi_gruppo(
            scroll_layout,
            "DONNA",
            "STYLE_LABEL_CATEGORIA_DONNA",
            [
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
                ("Tonalizzata Present Time", "25.00"),
            ],
        )

        self.lbl_nessun_servizio = QLabel("Nessun servizio trovato")
        self.lbl_nessun_servizio.setFont(QFont("Arial", 14))
        self.lbl_nessun_servizio.setStyleSheet("color: #8A7F6D; background: transparent;")
        self.lbl_nessun_servizio.hide()
        scroll_layout.addWidget(self.lbl_nessun_servizio)
        scroll_layout.addStretch(1)

        scroll_area.setWidget(scroll_content)
        scroll_area.viewport().setAutoFillBackground(False)
        left_layout.addWidget(scroll_area)
        
        main_layout.addWidget(left_container, 6)

        # --- DESTRA: RIEPILOGO STICKY & TOTALE ---
        right_frame = QFrame()
        right_frame.setMinimumWidth(420)
        right_frame.setStyleSheet(getattr(style, "STYLE_RIGHT_FRAME", ""))
        
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(12)

        lbl_riepilogo_title = QLabel("Riepilogo Conto")
        lbl_riepilogo_title.setStyleSheet(
            "font-size: 24px; font-weight: bold; color: #26221C; border: none; background: transparent;"
        )
        right_layout.addWidget(lbl_riepilogo_title)

        self.lista_riepilogo = QListWidget()
        self.lista_riepilogo.setFont(QFont("Arial", 16))
        self.lista_riepilogo.setStyleSheet(
            getattr(style, "STYLE_LIST_RIEPILOGO", "").replace("font-size: 13px", "font-size: 22px")
            + " QListWidget::item { padding: 8px 4px; font-size: 22px; }"
        )
        self.lista_riepilogo.setToolTip("Doppio click per togliere il servizio")
        self.lista_riepilogo.itemDoubleClicked.connect(self._rimuovi_servizio_riepilogo)
        right_layout.addWidget(self.lista_riepilogo)

        self.lbl_totale = QLabel("Totale: € 0.00")
        self.lbl_totale.setStyleSheet(
            getattr(style, "STYLE_LABEL_TOTALE", "").replace("font-size: 18px", "font-size: 28px")
        )
        right_layout.addWidget(self.lbl_totale)

        # Pulsanti Azione
        self.btn_conferma = QPushButton("Conferma Prezzo")
        self.btn_conferma.setAutoDefault(False)
        self.btn_conferma.setDefault(False)
        self.btn_conferma.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.btn_conferma.setCursor(Qt.PointingHandCursor)
        self.btn_conferma.setStyleSheet(getattr(style, "STYLE_BTN_CONFERMA", ""))
        self.btn_conferma.clicked.connect(self.accept)

        self.btn_annulla = QPushButton("Annulla")
        self.btn_annulla.setAutoDefault(False)
        self.btn_annulla.setDefault(False)
        self.btn_annulla.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.btn_annulla.setCursor(Qt.PointingHandCursor)
        self.btn_annulla.setStyleSheet(getattr(style, "STYLE_BTN_ANNULLA", ""))
        self.btn_annulla.clicked.connect(self.reject)

        right_layout.addWidget(self.btn_conferma)
        right_layout.addWidget(self.btn_annulla)

        main_layout.addWidget(right_frame, 4)
        self.calcola_totale()

    def _blocca_campi(self):
        """Giorno già passato: il prezzo si legge, non si cambia."""
        self.input_cerca.setReadOnly(True)
        self.input_cerca.setFocusPolicy(Qt.NoFocus)
        for card in self.servizi_widgets.values():
            card.blocca()
        try:
            self.lista_riepilogo.itemDoubleClicked.disconnect(self._rimuovi_servizio_riepilogo)
        except Exception:
            pass
        self.lista_riepilogo.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.lista_riepilogo.setToolTip("")
        self.btn_conferma.hide()
        self.btn_annulla.setText("Chiudi")

    def accept(self):
        if self.sola_lettura:
            self.reject()
            return
        super().accept()

    def _ripristina_servizi_scelti(self):
        """Se l'appuntamento ha già dei servizi, li mostra selezionati."""
        if not self._servizi_gia_scelti:
            return
        for voce in self._servizi_gia_scelti:
            card = self.servizi_widgets.get(voce.get("nome"))
            if card is None:
                continue
            prezzo = str(voce.get("prezzo") or "").replace("€", "").strip()
            if prezzo:
                card.prezzo_confermato = prezzo.replace(",", ".")
            card.txt_prezzo.setText(card.prezzo_listino)
            card.setChecked(True)
        self.calcola_totale()

    def _aggiungi_gruppo(self, layout, titolo, stile, dati):
        etichetta = QLabel(titolo)
        etichetta.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #8A7F6D; margin-top: 8px;"
            " background: transparent; border: none;"
        )
        etichetta.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        etichetta.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        layout.addWidget(etichetta)

        griglia = QGridLayout()
        griglia.setSpacing(10)
        griglia.setColumnStretch(0, 1)
        griglia.setColumnStretch(1, 1)

        cards = []
        for nome, prezzo in dati:
            card = ServizioCard(nome, prezzo, self.calcola_totale)
            card.txt_prezzo.textChanged.connect(self.calcola_totale)
            cards.append(card)
            self.servizi_widgets[nome] = card
        layout.addLayout(griglia)
        self._gruppi.append((etichetta, griglia, cards))
        self._disponi_griglia(griglia, cards, cards)

    def _disponi_griglia(self, griglia, cards, visibili):
        while griglia.count():
            griglia.takeAt(0)
        visibili_id = {id(card) for card in visibili}
        for card in cards:
            if id(card) not in visibili_id:
                card.hide()
        for idx, card in enumerate(visibili):
            griglia.addWidget(card, idx // 2, idx % 2)
            card.show()

    def filtra_servizi(self, testo):
        chiave = testo.strip()
        trovati = 0
        for etichetta, griglia, cards in self._gruppi:
            ordine = {id(card): indice for indice, card in enumerate(cards)}
            visibili = [
                card for card in cards
                if _servizio_corrisponde(card.nome_servizio, chiave)
            ]
            if chiave:
                visibili.sort(
                    key=lambda card: (
                        _punteggio_ricerca(card.nome_servizio, chiave),
                        ordine[id(card)],
                    )
                )
            self._disponi_griglia(griglia, cards, visibili)
            etichetta.setVisible(bool(visibili))
            trovati += len(visibili)
        self.lbl_nessun_servizio.setVisible(trovati == 0)

    def calcola_totale(self):
        totale = 0.0
        self.lista_riepilogo.clear()
        
        for nome, card in self.servizi_widgets.items():
            if card.isChecked():
                testo_prezzo = card.prezzo_per_conto().replace(',', '.').strip()
                try:
                    valore = float(testo_prezzo)
                    totale += valore
                    item = QListWidgetItem(f"• {nome}: € {valore:.2f}")
                    item.setFont(QFont("Arial", 16))
                    item.setData(Qt.UserRole, nome)
                    self.lista_riepilogo.addItem(item)
                except ValueError:
                    pass
                    
        self.totale_selezionato = totale
        self.lbl_totale.setText(f"Totale: € {totale:.2f}")

    def _rimuovi_servizio_riepilogo(self, item):
        nome = item.data(Qt.UserRole) if item is not None else None
        card = self.servizi_widgets.get(nome)
        if card is None:
            return
        card.setChecked(False)
        self.calcola_totale()

    def accetta_prezzo(self):
        self.accept()

    def get_prezzo_finale(self):
        return f"{self.totale_selezionato:.2f} €"

    def get_servizi_selezionati(self):
        """Nome e prezzo dei servizi spuntati, da mostrare alla riapertura."""
        scelti = []
        for nome, card in self.servizi_widgets.items():
            if not card.isChecked():
                continue
            scelti.append({
                "nome": nome,
                "prezzo": card.prezzo_per_conto(),
            })
        return scelti


def _leggi_servizi_salvati(valore):
    if not valore:
        return []
    if isinstance(valore, list):
        dati = valore
    else:
        try:
            dati = json.loads(valore)
        except (TypeError, ValueError):
            return []
    if not isinstance(dati, list):
        return []
    return [voce for voce in dati if isinstance(voce, dict) and voce.get("nome")]