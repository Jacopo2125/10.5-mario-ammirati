from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import QFrame, QTabWidget, QVBoxLayout

import style
from tabella_operatore import TabellaSingoloOperatoreWidget


class TabellaClienteWidget(QFrame):
    """Widget principale che raccoglie i tab distinti per Mario e Daniela."""

    richiedi_aggiornamento = Signal()

    # Segnali per la sincronizzazione con il form del nuovo appuntamento
    data_selezionata_cambiata = Signal(QDate)
    operatore_selezionato_cambiato = Signal(str)
    
    # 🆕 SEGNALE PER LO SLOT CLICCATO (Propaga l'orario all'esterno)
    segnale_slot_cliccato = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        self.tabs = QTabWidget()
        if hasattr(style, "FONT_FORM"):
            self.tabs.setFont(style.FONT_FORM)

        self.tab_mario = TabellaSingoloOperatoreWidget("Mario", parent=self)
        self.tab_daniela = TabellaSingoloOperatoreWidget("Daniela", parent=self)

        # Propaga i segnali dei singoli tab verso l'esterno
        self.tab_mario.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)
        self.tab_daniela.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)

        # Se i tab singoli emettono una data selezionata (es. tramite un calendario interno), la propaghiamo
        if hasattr(self.tab_mario, "data_cambiata"):
            self.tab_mario.data_cambiata.connect(self.data_selezionata_cambiata.emit)
        if hasattr(self.tab_daniela, "data_cambiata"):
            self.tab_daniela.data_cambiata.connect(self.data_selezionata_cambiata.emit)

        # --- 🔗 COLLEGAMENTO DINAMICO DEI CLICK SULLE TABELLE INTERNE ---
        for tab_op in (self.tab_mario, self.tab_daniela):
            if hasattr(tab_op, "segnale_slot_cliccato"):
                tab_op.segnale_slot_cliccato.connect(self.segnale_slot_cliccato.emit)
            elif hasattr(tab_op, "tableWidget"):
                tab_op.tableWidget.cellClicked.connect(lambda row, col, t=tab_op: self._gestisci_click_tabella_interna(t, row, col))
            elif hasattr(tab_op, "tabella"):
                tab_op.tabella.cellClicked.connect(lambda row, col, t=tab_op: self._gestisci_click_tabella_interna(t, row, col))
        # -------------------------------------------------------------

        self.tabs.addTab(self.tab_mario, "✂️ Mario")
        self.tabs.addTab(self.tab_daniela, "💇‍♀️ Daniela")

        # Intercetta il cambio di tab tra gli operatori (Mario <-> Daniela)
        self.tabs.currentChanged.connect(self._notifica_cambio_operatore)

        main_layout.addWidget(self.tabs)

        # Notifica l'operatore iniziale all'avvio
        self._notifica_cambio_operatore(self.tabs.currentIndex())

    def _gestisci_click_tabella_interna(self, tab_operatore, row, column):
        """Estrae l'orario dalla tabella del singolo operatore e lo emette se valido"""
        try:
            tabella = getattr(tab_operatore, "tableWidget", getattr(tab_operatore, "tabella", None))
            if tabella:
                item = tabella.item(row, column)
                if item and item.text():
                    testo = item.text().strip()
                    # Filtra in modo che prenda solo stringhe che sembrano un orario (es. "09:00")
                    if ":" in testo and len(testo) <= 5:
                        self.segnale_slot_cliccato.emit(testo)
        except Exception as e:
            print(f"Errore click tabella interna: {e}")

    def _notifica_cambio_operatore(self, index):
        """Invia il nome dell'operatore corrispondente al tab attivo"""
        widget_corrente = self.tabs.widget(index)
        if widget_corrente == self.tab_mario:
            self.operatore_selezionato_cambiato.emit("Mario")
        elif widget_corrente == self.tab_daniela:
            self.operatore_selezionato_cambiato.emit("Daniela")

    def imposta_dati(self, appuntamenti):
        self.tab_mario.imposta_dati(appuntamenti)
        self.tab_daniela.imposta_dati(appuntamenti)