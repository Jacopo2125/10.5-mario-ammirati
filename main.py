import sys

import db
import style
from nuovo_appuntamento import NuovoAppuntamentoWidget
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from tabella_cliente import TabellaClienteWidget
from tutti_pazienti import TuttiPazientiWidget
from cartella_cliente import CartellaClienteWidget


class FisiomiraApp(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("10.5 - MARIO AMMIRATI")
        self.resize(1150, 700)

        # Gestione Schede (Tabs)
        self.tabs = QTabWidget()

        # 1. Imposta il font per le schede
        if hasattr(style, "FONT_FORM"):
            self.tabs.tabBar().setFont(style.FONT_FORM)

        # 2. Imposta lo stile grafico
        if hasattr(style, "TAB_WIDGET_STYLE"):
            self.tabs.setStyleSheet(style.TAB_WIDGET_STYLE)

        self.setCentralWidget(self.tabs)

        self.tab_appuntamenti = QWidget()
        self.tab_pazienti = QWidget()
        self.tab_cartella_cliente = QWidget()

        self.tabs.addTab(self.tab_appuntamenti, "📋 Gestione Appuntamenti")
        self.tabs.addTab(self.tab_pazienti, "👥 Tabella Pazienti")
        self.tabs.addTab(self.tab_cartella_cliente, "📁 Cartella Cliente")

        self.init_tab_appuntamenti()
        self.init_tab_pazienti()
        self.init_tab_cartella_cliente()

        # Carica i dati dal DB all'avvio
        self.carica_appuntamenti()

        # ⏱️ Timer per Auto-Refresh (Sincronizzazione automatica tra postazioni ogni 10 secondi)
        self.timer_refresh = QTimer(self)
        self.timer_refresh.setInterval(10000)  # 10.000 ms = 10 secondi
        self.timer_refresh.timeout.connect(self.carica_appuntamenti)
        self.timer_refresh.start()

    def init_tab_appuntamenti(self):
        layout_principale = QHBoxLayout()
        self.tab_appuntamenti.setLayout(layout_principale)

        # --- SEZIONE SINISTRA: FORM INSERIMENTO ---
        self.form_nuovo_appuntamento = NuovoAppuntamentoWidget()
        self.form_nuovo_appuntamento.appuntamento_salvato.connect(
            self.carica_appuntamenti
        )
        layout_principale.addWidget(self.form_nuovo_appuntamento, stretch=1)

        # --- SEZIONE DESTRA: CALENDARIO E TABELLA TABELLA_CLIENTE ---
        self.tabella_cliente = TabellaClienteWidget()
        self.tabella_cliente.richiedi_aggiornamento.connect(
            self.carica_appuntamenti
        )
        layout_principale.addWidget(self.tabella_cliente, stretch=2)

    def init_tab_pazienti(self):
        """Inizializza la scheda dedicata allo storico generale degli appuntamenti/pazienti."""
        layout = QVBoxLayout()
        self.tab_pazienti.setLayout(layout)

        # Widget personalizzato proveniente da tutti_pazienti.py
        self.tabella_pazienti = TuttiPazientiWidget()

        # Connessione del segnale per aggiornare entrambe le tabelle se si elimina una riga
        self.tabella_pazienti.richiedi_aggiornamento.connect(
            self.carica_appuntamenti
        )

        layout.addWidget(self.tabella_pazienti)

    def init_tab_cartella_cliente(self):
        """📌 Inizializza la scheda dedicata alla cartella del singolo cliente."""
        layout = QVBoxLayout()
        self.tab_cartella_cliente.setLayout(layout)

        # Inizializza il widget della cartella cliente
        self.cartella_cliente_widget = CartellaClienteWidget()
        layout.addWidget(self.cartella_cliente_widget)

    def carica_appuntamenti(self):
        """Esegue la query sul DB e aggiorna contemporaneamente le tabelle e la tendina degli orari."""
        try:
            tutti_appuntamenti = db.get_all_appuntamenti()

            # 1. Aggiorna la tabella con vista settimanale (Tab 1)
            self.tabella_cliente.imposta_dati(tutti_appuntamenti)

            # 2. Aggiorna la tabella generale di tutti gli appuntamenti (Tab 2)
            self.tabella_pazienti.imposta_dati(tutti_appuntamenti)

            # 3. Aggiorna la cartella cliente se prevede un metodo di aggiornamento dati
            if hasattr(self, "cartella_cliente_widget") and hasattr(self.cartella_cliente_widget, "imposta_dati"):
                self.cartella_cliente_widget.imposta_dati(tutti_appuntamenti)

            # 4. Aggiorna automaticamente la tendina degli orari disponibili nel form d'inserimento
            if hasattr(self, "form_nuovo_appuntamento"):
                if hasattr(self.form_nuovo_appuntamento, "carica_orari_disponibili"):
                    self.form_nuovo_appuntamento.carica_orari_disponibili()
                elif hasattr(self.form_nuovo_appuntamento, "aggiorna_orari_disponibili"):
                    self.form_nuovo_appuntamento.aggiorna_orari_disponibili()
                elif hasattr(self.form_nuovo_appuntamento, "aggiorna_tendina_orari"):
                    self.form_nuovo_appuntamento.aggiorna_tendina_orari()

        except Exception as e:
            # Ferma temporaneamente il timer in caso di errore per evitare popup continui
            if hasattr(self, "timer_refresh") and self.timer_refresh.isActive():
                self.timer_refresh.stop()

            QMessageBox.critical(
                self,
                "Errore Database",
                f"Impossibile connettersi al database MySQL:\n{e}",
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FisiomiraApp()
    
    # 🖥️ Apre la finestra direttamente massimizzata
    window.showMaximized()
    sys.exit(app.exec())