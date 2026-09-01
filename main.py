import sys
import os
import db
import style
from nuovo_appuntamento import NuovoAppuntamentoWidget
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QLabel,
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

        # Widget centrale principale che conterrà l'header con il logo e i tab
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # --- CREAZIONE HEADER PROFESSIONALE CON LOGO CENTRATO E BORDER-RADIUS ---
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(5, 5, 5, 5)

        # Logo aziendale
        self.label_logo = QLabel()
        logo_path = os.path.join("image", "logo_10.5.jpg")
        
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            # Ridimensiona il logo mantenendo le proporzioni (es. altezza fissa di 110 pixel)
            pixmap_scaled = pixmap.scaledToHeight(60, Qt.SmoothTransformation)
            self.label_logo.setPixmap(pixmap_scaled)
            
            # Necessario per fare in modo che il border-radius tagli correttamente l'immagine pixmap
            self.label_logo.setScaledContents(False)
        else:
            self.label_logo.setText("<b>10.5 MARIO AMMIRATI</b>")
            
        # Per centrare il logo, aggiungiamo uno stretch a sinistra e uno a destra
        header_layout.addStretch()
        header_layout.addWidget(self.label_logo)
        header_layout.addStretch()

        # Aggiungiamo l'header al layout principale
        main_layout.addLayout(header_layout)
        # ---------------------------------------------

        # Tab Widget principale
        self.tabs = QTabWidget()

        if hasattr(style, "FONT_FORM"):
            self.tabs.tabBar().setFont(style.FONT_FORM)
        if hasattr(style, "TAB_WIDGET_STYLE"):
            self.tabs.setStyleSheet(style.TAB_WIDGET_STYLE)

        self.tab_appuntamenti = QWidget()
        self.tab_pazienti = QWidget()
        self.tab_cartella_cliente = QWidget()
        self.tab_prodotti = QWidget()

        self.tabs.addTab(self.tab_appuntamenti, "📋 Gestione Appuntamenti")
        self.tabs.addTab(self.tab_pazienti, "👥 Tabella Pazienti")
        self.tabs.addTab(self.tab_cartella_cliente, "📁 Cartella Cliente")
        self.tabs.addTab(self.tab_prodotti, "📦 Listino Prodotti")
        
        if hasattr(style, "FONT_BUTTON"):
            self.tabs.setFont(style.FONT_BUTTON)

        # Aggiungiamo le schede sotto l'header
        main_layout.addWidget(self.tabs)

        self.init_tab_appuntamenti()
        self.init_tab_pazienti()
        self.init_tab_cartella_cliente()
        self.init_tab_prodotti()

        self.carica_appuntamenti()

        # Timer per Auto-Refresh (Sincronizzazione automatica ogni 10 secondi)
        self.timer_refresh = QTimer(self)
        self.timer_refresh.setInterval(10000)
        self.timer_refresh.timeout.connect(self.carica_appuntamenti)
        self.timer_refresh.start()

    def init_tab_appuntamenti(self):
        layout_principale = QHBoxLayout()
        self.tab_appuntamenti.setLayout(layout_principale)

        self.form_nuovo_appuntamento = NuovoAppuntamentoWidget()
        self.form_nuovo_appuntamento.appuntamento_salvato.connect(self.carica_appuntamenti)
        layout_principale.addWidget(self.form_nuovo_appuntamento, stretch=1)

        self.tabella_cliente = TabellaClienteWidget()
        self.tabella_cliente.richiedi_aggiornamento.connect(self.carica_appuntamenti)
        
        # --- COLLEGAMENTI PER LA SINCRONIZZAZIONE (DATA E OPERATORE) ---
        if hasattr(self.tabella_cliente, "data_selezionata_cambiata"):
            self.tabella_cliente.data_selezionata_cambiata.connect(self.form_nuovo_appuntamento.imposta_data_esterna)
            
        if hasattr(self.tabella_cliente, "operatore_selezionato_cambiato"):
            self.tabella_cliente.operatore_selezionato_cambiato.connect(self.form_nuovo_appuntamento.imposta_operatore_esterno)
        # -------------------------------------------------------------

        # --- COLLEGAMENTO PER LO SLOT LIBERO CLICCATO ---
        if hasattr(self.tabella_cliente, "segnale_slot_cliccato"):
            self.tabella_cliente.segnale_slot_cliccato.connect(self.form_nuovo_appuntamento.imposta_orario_esterno)
        elif hasattr(self.tabella_cliente, "tableWidget"):
            self.tabella_cliente.tableWidget.cellClicked.connect(self._gestisci_click_slot)
        # -------------------------------------------------------------

        layout_principale.addWidget(self.tabella_cliente, stretch=2)

    def _gestisci_click_slot(self, row, column):
        """Metodo di supporto per catturare il click diretto sulla tabella slot se esposta"""
        try:
            item = self.tabella_cliente.tableWidget.item(row, column)
            if item and item.text():
                orario = item.text().strip()
                if hasattr(self.form_nuovo_appuntamento, "imposta_orario_esterno"):
                    self.form_nuovo_appuntamento.imposta_orario_esterno(orario)
        except Exception as e:
            print(f"Errore gestione click slot: {e}")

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
        """Esegue la query sul DB e aggiorna tutti i widget e le viste in sincronia."""
        try:
            tutti_appuntamenti = db.get_all_appuntamenti()

            self.tabella_cliente.imposta_dati(tutti_appuntamenti)
            self.tabella_pazienti.imposta_dati(tutti_appuntamenti)
            self.cartella_cliente_widget.aggiorna_dati_automatico(tutti_appuntamenti)

            if hasattr(self.form_nuovo_appuntamento, "aggiorna_tutto"):
                self.form_nuovo_appuntamento.aggiorna_tutto()
            elif hasattr(self.form_nuovo_appuntamento, "aggiorna_orari_disponibili"):
                self.form_nuovo_appuntamento.aggiorna_orari_disponibili()

        except Exception as e:
            print(f"Errore aggiornamento dati: {e}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MarioammiratiApp()
    window.showMaximized()
    sys.exit(app.exec())