from datetime import datetime, timedelta
import style
import db
from modifica_appuntamento import DialogModificaAppuntamento
from servizio import DialogSelezioneServizi  # Assicurati che l'import sia corretto in base al nome del tuo file dei servizi

from PySide6.QtCore import QDate, QTime, Qt, Signal
from PySide6.QtGui import QColor, QFont, QWheelEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class SettimanaWidget(QFrame):
    """Widget per gestire lo scroll della rotellina mouse sulla barra della settimana."""

    def __init__(self, parent_tabella=None):
        super().__init__()
        self.parent_tabella = parent_tabella

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta > 0:
            self.parent_tabella.settimana_precedente()
        elif delta < 0:
            self.parent_tabella.settimana_successiva()
        event.accept()


class TabellaSingoloOperatoreWidget(QFrame):
    """Widget agenda a slot orari da 15 minuti per un singolo operatore."""

    richiedi_aggiornamento = Signal()

    def __init__(self, operatore_nome, parent=None):
        super().__init__(parent)
        self.operatore_nome = operatore_nome
        self.tutti_appuntamenti = []
        self.data_selezionata_filtro = QDate.currentDate().toString("yyyy-MM-dd")
        self.lunedicorrente = QDate.currentDate().addDays(
            -(QDate.currentDate().dayOfWeek() - 1)
        )
        
        # Genera gli slot orari di 15 minuti dalle 08:00 alle 20:00
        self.orari_slots = self._genera_orari_15min("08:00", "20:00")
        self.init_ui()

    def _genera_orari_15min(self, ora_inizio, ora_fine):
        """Genera una lista di orari in formato 'HH:MM' a intervalli di 15 min."""
        fmt = "%H:%M"
        t_curr = datetime.strptime(ora_inizio, fmt)
        t_end = datetime.strptime(ora_fine, fmt)
        slots = []
        while t_curr < t_end:
            slots.append(t_curr.strftime(fmt))
            t_curr += timedelta(minutes=15)
        return slots

    def init_ui(self):
        right_layout = QVBoxLayout()
        self.setLayout(right_layout)

        # --- CALENDARIO SETTIMANALE ---
        cal_card = SettimanaWidget(parent_tabella=self)
        if hasattr(style, "SETTIMANA_WIDGET_STYLE"):
            cal_card.setStyleSheet(style.SETTIMANA_WIDGET_STYLE)

        cal_layout = QVBoxLayout()
        cal_card.setLayout(cal_layout)

        header_cal = QHBoxLayout()
        self.lbl_mese_anno = QLabel()
        if hasattr(style, "FONT_HEADER_CAL"):
            self.lbl_mese_anno.setFont(style.FONT_HEADER_CAL)
        if hasattr(style, "LBL_MESE_ANNO_STYLE"):
            self.lbl_mese_anno.setStyleSheet(style.LBL_MESE_ANNO_STYLE)
        self.lbl_mese_anno.setAlignment(Qt.AlignCenter)

        header_cal.addStretch()
        header_cal.addWidget(self.lbl_mese_anno)
        header_cal.addStretch()
        cal_layout.addLayout(header_cal)

        self.days_layout = QHBoxLayout()
        self.day_buttons_group = QButtonGroup(self)
        self.day_buttons_group.setExclusive(True)

        cal_layout.addLayout(self.days_layout)
        right_layout.addWidget(cal_card)

        # --- BARRA DI RICERCA ---
        search_layout = QHBoxLayout()
        lbl_ricerca = QLabel(f"🔍 Cerca Cliente ({self.operatore_nome}):")
        if hasattr(style, "FONT_INPUT"):
            lbl_ricerca.setFont(style.FONT_INPUT)
        search_layout.addWidget(lbl_ricerca)

        self.input_ricerca = QLineEdit()
        self.input_ricerca.setPlaceholderText("Scrivi il nome del cliente per evidenziare...")
        if hasattr(style, "FONT_INPUT"):
            self.input_ricerca.setFont(style.FONT_INPUT)
        self.input_ricerca.textChanged.connect(self.filtra_appuntamenti)
        search_layout.addWidget(self.input_ricerca)
        right_layout.addLayout(search_layout)

        # --- TABELLA AGENDA A 5 COLONNE ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Ora", "Nome e Cognome", "Telefono", "Note", "Prezzo"])

        if hasattr(style, "TABELLA_STYLE"):
            self.table.setStyleSheet(style.TABELLA_STYLE)

        if hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        # Configurazione proporzioni e ridimensionamento colonne
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Ora: stretta automatica
        header.setSectionResizeMode(1, QHeaderView.Interactive)       # Nome e Cognome: ridimensionabile
        header.setSectionResizeMode(2, QHeaderView.Interactive)       # Telefono: ridimensionabile
        header.setSectionResizeMode(3, QHeaderView.Stretch)           # Note: si allarga occupando lo spazio principale
        header.setSectionResizeMode(4, QHeaderView.Fixed)             # Prezzo: larghezza fissa
        
        # Impostazione larghezze iniziali dedicate (Nome e Cognome allargato a 220)
        self.table.setColumnWidth(0, 65)   # Ora
        self.table.setColumnWidth(1, 220)  # Nome e Cognome (più largo)
        self.table.setColumnWidth(2, 110)  # Telefono
        self.table.setColumnWidth(4, 110)  # Prezzo

        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        
        # --- COLLEGAMENTO PER ESCLUDERE IL PREZZO DALLA SELEZIONE ---
        self.table.itemSelectionChanged.connect(self._limita_selezione_senza_prezzo)

        # --- COLLEGAMENTO DOPPIO CLICK SULLA RIGA ---
        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)

        # --- COLLEGAMENTO CLICK SINGOLO SULLA CELLA (Gestisce colonna prezzo) ---
        self.table.cellClicked.connect(self.on_cell_clicked)

        right_layout.addWidget(self.table)

        # --- BARRA AZIONI ---
        azioni_layout = QHBoxLayout()

        btn_modifica = QPushButton("✏️ Modifica Appuntamento")
        if hasattr(style, "BTN_MODIFICA_STYLE"):
            btn_modifica.setStyleSheet(style.BTN_MODIFICA_STYLE)
        btn_modifica.clicked.connect(self.modifica_appuntamento)
        azioni_layout.addWidget(btn_modifica)

        btn_elimina = QPushButton("🗑️ Elimina Appuntamento")
        if hasattr(style, "BTN_ELIMINA_STYLE"):
            btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        btn_elimina.clicked.connect(self.elimina_appuntamento)
        azioni_layout.addWidget(btn_elimina)

        right_layout.addLayout(azioni_layout)

    def _limita_selezione_senza_prezzo(self):
        """Mantiene selezionata tutta la riga escludendo la colonna Prezzo (indice 4)."""
        self.table.blockSignals(True)
        for item in self.table.selectedItems():
            if item.column() == 4:  # Indice 4 = Prezzo
                item.setSelected(False)
        self.table.blockSignals(False)

    def aggiorna_striscia_settimanale(self):
        while self.days_layout.count():
            item = self.days_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        giorni_ita = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
        mesi_ita = [
            "Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
            "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"
        ]

        if self.data_selezionata_filtro:
            qdate_target = QDate.fromString(
                self.data_selezionata_filtro, "yyyy-MM-dd"
            )
        else:
            qdate_target = self.lunedicorrente

        self.lbl_mese_anno.setText(
            f"{qdate_target.day()} {mesi_ita[qdate_target.month()-1]}"
            f" {qdate_target.year()}"
        )

        btn_prev = QPushButton("◀")
        btn_prev.setFixedSize(40, 80)
        btn_prev.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "NAV_BTN_STYLE"):
            btn_prev.setStyleSheet(style.NAV_BTN_STYLE)
        btn_prev.clicked.connect(self.settimana_precedente)
        self.days_layout.addWidget(btn_prev)

        for i in range(7):
            giorno_date = self.lunedicorrente.addDays(i)
            str_date = giorno_date.toString("yyyy-MM-dd")

            btn_giorno = QPushButton()
            btn_giorno.setCheckable(True)
            btn_giorno.setFixedSize(65, 80)
            btn_giorno.setCursor(Qt.PointingHandCursor)

            btn_layout = QVBoxLayout(btn_giorno)
            btn_layout.setContentsMargins(0, 8, 0, 8)
            btn_layout.setSpacing(2)

            lbl_numero = QLabel(str(giorno_date.day()))
            if hasattr(style, "FONT_DAY_NUMBER"):
                lbl_numero.setFont(style.FONT_DAY_NUMBER)
            lbl_numero.setAlignment(Qt.AlignCenter)

            lbl_nome = QLabel(giorni_ita[i])
            if hasattr(style, "FONT_DAY_NAME"):
                lbl_nome.setFont(style.FONT_DAY_NAME)
            lbl_nome.setAlignment(Qt.AlignCenter)

            btn_layout.addWidget(lbl_numero)
            btn_layout.addWidget(lbl_nome)

            if self.data_selezionata_filtro == str_date:
                if hasattr(style, "DAY_BTN_SELECTED_STYLE"):
                    btn_giorno.setStyleSheet(style.DAY_BTN_SELECTED_STYLE)
                    lbl_numero.setStyleSheet(style.DAY_TEXT_SELECTED_STYLE)
                    lbl_nome.setStyleSheet(style.DAY_TEXT_SELECTED_STYLE)
            else:
                if hasattr(style, "DAY_BTN_NORMAL_STYLE"):
                    btn_giorno.setStyleSheet(style.DAY_BTN_NORMAL_STYLE)
                    lbl_numero.setStyleSheet(style.DAY_TEXT_NORMAL_STYLE)
                    lbl_nome.setStyleSheet(style.DAY_TEXT_NORMAL_STYLE)

            btn_giorno.clicked.connect(
                lambda checked, d=str_date: self.seleziona_giorno_filtro(d)
            )
            self.days_layout.addWidget(btn_giorno)

        btn_next = QPushButton("▶")
        btn_next.setFixedSize(40, 80)
        btn_next.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "NAV_BTN_STYLE"):
            btn_next.setStyleSheet(style.NAV_BTN_STYLE)
        btn_next.clicked.connect(self.settimana_successiva)
        self.days_layout.addWidget(btn_next)

    def settimana_precedente(self):
        self.lunedicorrente = self.lunedicorrente.addDays(-7)
        self.aggiorna_striscia_settimanale()

    def settimana_successiva(self):
        self.lunedicorrente = self.lunedicorrente.addDays(7)
        self.aggiorna_striscia_settimanale()

    def seleziona_giorno_filtro(self, data_str):
        self.data_selezionata_filtro = data_str
        self.aggiorna_striscia_settimanale()
        self.filtra_appuntamenti()

    def imposta_dati(self, appuntamenti):
        """Distribuisce i dati ricevuti e preserva la data attualmente selezionata dall'utente."""
        self.tutti_appuntamenti = [
            app for app in appuntamenti 
            if app.get("operatore", "Mario") == self.operatore_nome
        ]
        
        if self.data_selezionata_filtro:
            qdate_sel = QDate.fromString(self.data_selezionata_filtro, "yyyy-MM-dd")
            if qdate_sel.isValid():
                self.lunedicorrente = qdate_sel.addDays(-(qdate_sel.dayOfWeek() - 1))

        self.aggiorna_striscia_settimanale()
        self.filtra_appuntamenti()

    def filtra_appuntamenti(self):
        testo_ricerca = self.input_ricerca.text().lower().strip()

        app_del_giorno = [
            app for app in self.tutti_appuntamenti
            if str(app.get("data_appuntamento")) == self.data_selezionata_filtro
        ]

        mappa_orari = {}
        for app in app_del_giorno:
            ora_raw = str(app.get("ora_appuntamento", ""))
            parti = ora_raw.split(":")
            if len(parti) >= 2:
                ora_key = f"{parti[0].zfill(2)}:{parti[1].zfill(2)}"
                
                durata_minuti = int(app.get("durata_minuti", 15))
                num_slots = max(1, durata_minuti // 15)

                fmt = "%H:%M"
                try:
                    t_start = datetime.strptime(ora_key, fmt)
                    for s in range(num_slots):
                        t_slot = (t_start + timedelta(minutes=15 * s)).strftime(fmt)
                        mappa_orari[t_slot] = app
                except ValueError:
                    pass

        self.table.setRowCount(len(self.orari_slots))

        colore_libero = QColor("#d4edda")    # Verde Chiaro
        testo_libero = QColor("#155724")     # Verde Scuro
        colore_occupato = QColor("#f8d7da")    # Rosso/Rosa Chiaro
        testo_occupato = QColor("#721c24")     # Rosso Scuro

        for row_idx, ora_slot in enumerate(self.orari_slots):
            item_ora = QTableWidgetItem(ora_slot)
            item_ora.setTextAlignment(Qt.AlignCenter)
            
            font_ora = QFont()
            font_ora.setBold(True)
            item_ora.setFont(font_ora)

            item_nome = QTableWidgetItem("")
            item_tel = QTableWidgetItem("")
            item_note = QTableWidgetItem("")
            item_prezzo = QTableWidgetItem("")

            if ora_slot in mappa_orari:
                app = mappa_orari[ora_slot]
                paziente = str(app.get("paziente", ""))
                telefono = str(app.get("telefono", ""))
                note = str(app.get("note", ""))
                
                valore_prezzo = app.get("prezzi")
                if valore_prezzo is not None and str(valore_prezzo).strip() != "":
                    prezzo_pulito = str(valore_prezzo).replace("€", "").strip()
                    prezzo = f"{prezzo_pulito} €"
                else:
                    prezzo = ""

                match_ricerca = False
                if testo_ricerca and (testo_ricerca in paziente.lower() or testo_ricerca in telefono.lower()):
                    match_ricerca = True

                item_nome.setText(f"🔍⭐ {paziente}" if match_ricerca else paziente)
                item_tel.setText(telefono)
                item_note.setText(note)
                item_prezzo.setText(prezzo)

                item_ora.setData(Qt.UserRole, app)

                for item in (item_ora, item_nome, item_tel, item_note, item_prezzo):
                    item.setBackground(colore_occupato)
                    item.setForeground(testo_occupato)
                    if hasattr(style, "FONT_INPUT"):
                        item.setFont(style.FONT_INPUT)
            else:
                item_ora.setData(Qt.UserRole, None)
                item_prezzo.setText("")

                for item in (item_ora, item_nome, item_tel, item_note, item_prezzo):
                    item.setBackground(colore_libero)
                    item.setForeground(testo_libero)
                    if hasattr(style, "FONT_INPUT"):
                        item.setFont(style.FONT_INPUT)

            self.table.setItem(row_idx, 0, item_ora)
            self.table.setItem(row_idx, 1, item_nome)
            self.table.setItem(row_idx, 2, item_tel)
            self.table.setItem(row_idx, 3, item_note)
            self.table.setItem(row_idx, 4, item_prezzo)

    def on_cell_clicked(self, row, column):
        """Intercetta il clic sulla colonna 4 (Prezzo) per aprire il dialogo dei servizi."""
        if column == 4:  # Colonna Prezzo
            app_data = self.table.item(row, 0).data(Qt.UserRole)
            if not app_data:
                return  # Slot vuoto, non fare nulla
            
            dialog = DialogSelezioneServizi(parent=self)
            if dialog.exec():
                nuovo_prezzo = dialog.get_prezzo_finale()
                app_id = app_data.get("id")
                
                try:
                    db.aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo)
                    self.richiedi_aggiornamento.emit()
                except Exception as e:
                    QMessageBox.critical(self, "Errore", f"Impossibile aggiornare il prezzo:\n{e}")

    def on_cell_double_clicked(self, row, column):
        self.modifica_appuntamento()

    def modifica_appuntamento(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona uno slot occupato dalla tabella!"
            )
            return

        app_data = self.table.item(selected_row, 0).data(Qt.UserRole)
        if not app_data:
            QMessageBox.information(
                self, "Slot Libero", "Lo slot selezionato è LIBERO. Per aggiungere un appuntamento usa la sezione di inserimento."
            )
            return

        dialog = DialogModificaAppuntamento(app_data, parent=self)
        if dialog.exec():
            self.richiedi_aggiornamento.emit()

    def elimina_appuntamento(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(
                self, "Attenzione", "Seleziona prima uno slot dalla tabella!"
            )
            return

        app_data = self.table.item(selected_row, 0).data(Qt.UserRole)
        if not app_data:
            QMessageBox.information(
                self, "Slot Libero", "Lo slot selezionato è già libero!"
            )
            return

        app_id = app_data["id"]
        paziente = app_data["paziente"]

        conferma = QMessageBox.question(
            self,
            "Conferma Eliminazione",
            f"Sei sicuro di voler eliminare l'appuntamento di '{paziente}'?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if conferma == QMessageBox.Yes:
            try:
                db.delete_appuntamento(app_id)
                self.richiedi_aggiornamento.emit()
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Errore Eliminazione",
                    f"Errore durante la cancellazione:\n{e}",
                )


class TabellaClienteWidget(QFrame):
    """Widget principale che raccoglie i tab distinti per Mario e Daniela."""

    richiedi_aggiornamento = Signal()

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

        self.tab_mario.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)
        self.tab_daniela.richiedi_aggiornamento.connect(self.richiedi_aggiornamento.emit)

        self.tabs.addTab(self.tab_mario, "✂️ Mario")
        self.tabs.addTab(self.tab_daniela, "💇‍♀️ Daniela")

        main_layout.addWidget(self.tabs)

    def imposta_dati(self, appuntamenti):
        self.tab_mario.imposta_dati(appuntamenti)
        self.tab_daniela.imposta_dati(appuntamenti)