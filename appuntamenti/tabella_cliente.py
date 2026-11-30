from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import QFrame, QTabWidget, QVBoxLayout

from core import style
from appuntamenti.tabella_operatore import TabellaSingoloOperatoreWidget
from interfaccia.widgets_utili import installa_deselezione_al_clic


class TabellaClienteWidget(QFrame):
    """Widget principale che raccoglie i tab distinti per Mario e Daniela."""

    richiedi_aggiornamento = Signal()

    data_selezionata_cambiata = Signal(QDate)
    operatore_selezionato_cambiato = Signal(str)

    # Clic su uno slot libero: operatore e orario ("HH:mm")
    segnale_slot_cliccato = Signal(str, str)
    # Pulsante "Aggiungi Appuntamento": nome operatore del tab attivo
    nuovo_appuntamento_richiesto = Signal(str)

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

        self.tab_mario.orario_selezionato_esterno.connect(
            lambda ora: self.segnale_slot_cliccato.emit("Mario", ora)
        )
        self.tab_daniela.orario_selezionato_esterno.connect(
            lambda ora: self.segnale_slot_cliccato.emit("Daniela", ora)
        )
        self.tab_mario.nuovo_appuntamento_richiesto.connect(
            lambda: self.nuovo_appuntamento_richiesto.emit("Mario")
        )
        self.tab_daniela.nuovo_appuntamento_richiesto.connect(
            lambda: self.nuovo_appuntamento_richiesto.emit("Daniela")
        )

        self.tabs.addTab(self.tab_mario, "✂️ Mario")
        self.tabs.addTab(self.tab_daniela, "💇‍♀️ Daniela")

        # Intercetta il cambio di tab tra gli operatori (Mario <-> Daniela)
        self.tabs.currentChanged.connect(self._notifica_cambio_operatore)

        main_layout.addWidget(self.tabs)
        pulsanti = []
        for tab in (self.tab_mario, self.tab_daniela):
            pulsanti.extend((tab.btn_modifica, tab.btn_elimina))
        installa_deselezione_al_clic(
            [self.tab_mario.table, self.tab_daniela.table],
            pulsanti,
        )

        # Notifica l'operatore iniziale all'avvio
        self._notifica_cambio_operatore(self.tabs.currentIndex())

    def tab_per_operatore(self, nome):
        if str(nome).strip().lower() == "daniela":
            return self.tab_daniela
        return self.tab_mario

    def data_operatore(self, nome):
        tab = self.tab_per_operatore(nome)
        return getattr(tab, "data_selezionata_filtro", None)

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