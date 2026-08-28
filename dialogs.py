# dialogs.py
from PySide6.QtCore import Qt, QStringListModel
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QCompleter,
)
import style
import db
from modifica_appuntamento import DialogModificaAppuntamento
from servizio import DialogSelezioneServizi

class DialogNuovoAppuntamento(QDialog):
    """Finestra di dialogo per inserire nome, cognome e telefono quando si clicca su uno slot libero."""
    
    def __init__(self, operatore, data, ora, parent=None):
        super().__init__(parent)
        
        # Converte la data (es. '2026-08-28') in formato "giorno mese anno" (es. '28 agosto 2026')
        data_formattata = data
        try:
            parti = str(data).split("-")
            if len(parti) == 3:
                mesi = {
                    "01": "gennaio", "02": "febbraio", "03": "marzo", 
                    "04": "aprile", "05": "maggio", "06": "giugno", 
                    "07": "luglio", "08": "agosto", "09": "settembre", 
                    "10": "ottobre", "11": "novembre", "12": "dicembre"
                }
                anno, mese, giorno = parti[0], parti[1], parti[2]
                nome_mese = mesi.get(mese, mese)
                data_formattata = f"{int(giorno)} {nome_mese} {anno}"
        except Exception:
            pass

        self.setWindowTitle(f"Nuovo Appuntamento - {operatore} ({data_formattata} ore {ora})")
        self.setFixedSize(400, 220)
        
        self.operatore = operatore
        self.data = data
        self.ora = ora
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(6)  # Riduce lo spazio verticale tra gli elementi
        
        # --- ETICHETTA E CAMPO NOME E COGNOME CLIENTE ---
        label_nome = QLabel("Nome e Cognome Cliente:")
        if hasattr(style, "FONT_FORM"):
            label_nome.setFont(style.FONT_FORM)
        label_nome.setStyleSheet("margin-bottom: -4px;")  # Elimina l'eventuale alone di spazio sotto l'etichetta
            
        self.input_nome_cognome = QLineEdit()
        self.input_nome_cognome.setPlaceholderText("es. Mario Rossi")
        if hasattr(style, "FONT_INPUT"):
            self.input_nome_cognome.setFont(style.FONT_INPUT)
            
        # Configurazione del Completer per la ricerca/autocompletamento
        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.input_nome_cognome.setCompleter(self.completer)
        
        # Connessioni per gestire la selezione o la fine scrittura
        self.completer.activated.connect(self._on_cliente_selezionato)
        if self.completer.popup():
            self.completer.popup().clicked.connect(self._on_popup_cliccato)
        self.input_nome_cognome.editingFinished.connect(self._auto_compila_telefono)

        # --- ETICHETTA E CAMPO TELEFONO ---
        label_telefono = QLabel("Telefono:")
        if hasattr(style, "FONT_FORM"):
            label_telefono.setFont(style.FONT_FORM)
        label_telefono.setStyleSheet("margin-top: 4px; margin-bottom: -4px;")
            
        self.input_telefono = QLineEdit()
        self.input_telefono.setPlaceholderText("es. 333 123 4567")
        if hasattr(style, "FONT_INPUT"):
            self.input_telefono.setFont(style.FONT_INPUT)
            
        layout.addWidget(label_nome)
        layout.addWidget(self.input_nome_cognome)
        layout.addWidget(label_telefono)
        layout.addWidget(self.input_telefono)
        
        layout.addSpacing(6) # Spaziatura extra prima dei pulsanti
        
        btn_layout = QHBoxLayout()
        btn_annulla = QPushButton("Annulla")
        btn_annulla.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "STYLE_BTN_ANNULLA"):
            btn_annulla.setStyleSheet(style.STYLE_BTN_ANNULLA)
        btn_annulla.clicked.connect(self.reject)
        
        btn_salva = QPushButton("💾 Salva")
        btn_salva.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "BTN_MODIFICA_STYLE"):
            btn_salva.setStyleSheet(style.BTN_MODIFICA_STYLE)
        btn_salva.clicked.connect(self.salva)
        
        btn_layout.addWidget(btn_annulla)
        btn_layout.addWidget(btn_salva)
        layout.addLayout(btn_layout)

        # Carica la lista dei clienti all'avvio del dialog
        self.aggiorna_autocompletamento()

    def aggiorna_autocompletamento(self):
        """Carica dal database la lista dei pazienti/clienti filtrata per l'operatore corrente."""
        try:
            if hasattr(db, "get_tutti_pazienti"):
                # Passa l'operatore corrente alla funzione del database
                pazienti = db.get_tutti_pazienti(self.operatore)
                self.completer.setModel(QStringListModel(pazienti, self))
        except Exception as e:
            print(f"Errore caricamento lista clienti nel Dialog: {e}")

    def _on_cliente_selezionato(self, nome_cliente: str):
        if nome_cliente:
            self.input_nome_cognome.setText(nome_cliente)
            self._cerca_e_imposta_telefono(nome_cliente)

    def _on_popup_cliccato(self, index):
        """Gestisce il click del mouse sul menu a tendina del completamento"""
        nome_cliente = index.data(Qt.DisplayRole)
        if nome_cliente:
            self.input_nome_cognome.setText(nome_cliente)
            self._cerca_e_imposta_telefono(nome_cliente)

    def _auto_compila_telefono(self):
        """Compila il telefono quando l'utente finisce di digitare o esce dal campo"""
        nome_cliente = self.input_nome_cognome.text().strip()
        if nome_cliente:
            self._cerca_e_imposta_telefono(nome_cliente)

    def _cerca_e_imposta_telefono(self, nome_cliente: str):
        """Interroga il database per recuperare il telefono associato al cliente."""
        try:
            if hasattr(db, "get_telefono_by_cliente"):
                telefono = db.get_telefono_by_cliente(nome_cliente)
                if telefono:
                    self.input_telefono.setText(str(telefono))
        except Exception as e:
            print(f"Errore recupero telefono dal DB: {e}")

    def salva(self):
        cliente = self.input_nome_cognome.text().strip()
        telefono = self.input_telefono.text().strip()
        
        if not cliente:
            QMessageBox.warning(self, "Attenzione", "Il campo 'Nome e Cognome Cliente' è obbligatorio.")
            return
            
        try:
            db.add_appuntamento(
                cliente=cliente,
                telefono=telefono,
                data=self.data,
                ora=self.ora,
                note="",
                operatore=self.operatore
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile salvare l'appuntamento:\n{e}")


