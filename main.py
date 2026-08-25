import sys
import db
import style
from nuovo_appuntamento import NuovoAppuntamentoWidget
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from tabella_cliente import TabellaClienteWidget
from tutti_pazienti import TuttiPazientiWidget
from cartella_cliente import CartellaClienteWidget
from listino_prodotti import ListinoProdottiApp


class MarioammiratiApp(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("10.5 - MARIO AMMIRATI")
        self.resize(1150, 700)

        self.tabs = QTabWidget()

        if hasattr(style, "FONT_FORM"):
            self.tabs.tabBar().setFont(style.FONT_FORM)
        if hasattr(style, "TAB_WIDGET_STYLE"):
            self.tabs.setStyleSheet(style.TAB_WIDGET_STYLE)

        self.setCentralWidget(self.tabs)

        self.tab_appuntamenti = QWidget()
        self.tab_pazienti = QWidget()
        self.tab_cartella_cliente = QWidget()
        self.tab_prodotti = QWidget()

        self.tabs.addTab(self.tab_appuntamenti, "📋 Gestione Appuntamenti")
        self.tabs.addTab(self.tab_pazienti, "👥 Tabella Pazienti")
        self.tabs.addTab(self.tab_cartella_cliente, "📁 Cartella Cliente")
        self.tabs.addTab(self.tab_prodotti, "📦 Listino Prodotti")

        self.init_tab_appuntamenti()
        self.init_tab_pazienti()
        self.init_tab_cartella_cliente()
        self.init_tab_prodotti()

        self.carica_appuntamenti()

        # Timer per Auto-Refresh (Sincronizzazione automatica)
        self.timer_refresh = QTimer(self)
        self.timer_refresh.setInterval(10000)
        self.timer_refresh.timeout.connect(self.carica_appuntamenti)
        self.timer_refresh.start()

    def init_tab_appuntamenti(self):
        layout_principale = QHBoxLayout()
        self.tab_appuntamenti.setLayout(layout_principale)

        self.form_nuovo_appuntamento = NuovoAppuntamentoWidget()
        # Quando un appuntamento viene salvato/modificato, forziamo il refresh immediato
        self.form_nuovo_appuntamento.appuntamento_salvato.connect(self.carica_appuntamenti)
        layout_principale.addWidget(self.form_nuovo_appuntamento, stretch=1)

        self.tabella_cliente = TabellaClienteWidget()
        self.tabella_cliente.richiedi_aggiornamento.connect(self.carica_appuntamenti)
        layout_principale.addWidget(self.tabella_cliente, stretch=2)

    def init_tab_pazienti(self):
        layout = QVBoxLayout()
        self.tab_pazienti.setLayout(layout)
        self.tabella_pazienti = TuttiPazientiWidget()
        self.tabella_pazienti.richiedi_aggiornamento.connect(self.carica_appuntamenti)
        layout.addWidget(self.tabella_pazienti)

    def init_tab_cartella_cliente(self):
        layout = QVBoxLayout()
        self.tab_cartella_cliente.setLayout(layout)
        self.cartella_cliente_widget = CartellaClienteWidget()
        layout.addWidget(self.cartella_cliente_widget)

    def init_tab_prodotti(self):
        layout = QVBoxLayout()
        self.tab_prodotti.setLayout(layout)
        self.listino_prodotti_widget = ListinoProdottiApp()
        layout.addWidget(self.listino_prodotti_widget)

    def carica_appuntamenti(self):
        """Esegue la query sul DB e aggiorna tutto in sincronia."""
        try:
            tutti_appuntamenti = db.get_all_appuntamenti()

            # 1. Aggiorna Tabella Settimanale
            self.tabella_cliente.imposta_dati(tutti_appuntamenti)

            # 2. Aggiorna Tabella Generale Pazienti
            self.tabella_pazienti.imposta_dati(tutti_appuntamenti)

            # 3. Aggiorna Cartella Cliente
            self.cartella_cliente_widget.aggiorna_dati_automatico(tutti_appuntamenti)

            # 4. Aggiorna tendina orari
            if hasattr(self.form_nuovo_appuntamento, "carica_orari_disponibili"):
                self.form_nuovo_appuntamento.carica_orari_disponibili()

        except Exception as e:
            print(f"Errore aggiornamento dati: {e}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MarioammiratiApp()
    window.showMaximized()
    sys.exit(app.exec())