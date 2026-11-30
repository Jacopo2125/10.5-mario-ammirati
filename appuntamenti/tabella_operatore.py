# tabella_operatore.py
from datetime import datetime, timedelta, date
from core.style import FONT_INPUT, FONT_BUTTON
from PySide6.QtCore import QDate, QItemSelectionModel, Qt, Signal, QSize, QPoint
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCalendarWidget,   
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core import style
from core import db
from interfaccia.widgets_utili import (
    SettimanaWidget,
    abilita_toggle_deseleziona_riga,
)
from appuntamenti.modifica_appuntamento import DialogModificaAppuntamento
from prodotti.servizio import DialogSelezioneServizi
from PySide6.QtGui import QIcon
from PySide6.QtCore import QSize


def _data_messaggio(valore):
    """Converte la data dell'appuntamento nel formato usato dal messaggio WhatsApp."""
    if isinstance(valore, QDate) and valore.isValid():
        return valore
    if hasattr(valore, "year") and hasattr(valore, "month") and hasattr(valore, "day"):
        return QDate(int(valore.year), int(valore.month), int(valore.day))
    testo = str(valore or "").strip()[:10]
    for fmt in ("yyyy-MM-dd", "dd/MM/yyyy"):
        data = QDate.fromString(testo, fmt)
        if data.isValid():
            return data
    return QDate.currentDate()


class _EtichettaCalendario(QLabel):
    cliccata = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.cliccata.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class TabellaSingoloOperatoreWidget(QFrame):
    """Widget agenda a slot orari da 15 minuti per un singolo operatore."""

    richiedi_aggiornamento = Signal()
    
    # Segnale per comunicare il cambio data verso l'esterno
    data_cambiata = Signal(QDate)
    
    # Orario di uno slot libero cliccato ("HH:mm")
    orario_selezionato_esterno = Signal(str)
    # Pulsante "Aggiungi Appuntamento"
    nuovo_appuntamento_richiesto = Signal()

    def __init__(self, operatore_nome, parent=None):
        super().__init__(parent)
        self.operatore_nome = operatore_nome
        self.tutti_appuntamenti = []
        self.data_selezionata_filtro = QDate.currentDate().toString("yyyy-MM-dd")
        self.lunedicorrente = QDate.currentDate().addDays(
            -(QDate.currentDate().dayOfWeek() - 1)
        )
        
        self.orari_slots = self._genera_orari_15min("08:00", "21:00")
        self._giorno_prima_della_ricerca = None
        self.init_ui()

    def _genera_orari_15min(self, ora_inizio, ora_fine):
        """Slot da 15 minuti, dall'ora di inizio a quella di fine comprese."""
        fmt = "%H:%M"
        t_curr = datetime.strptime(ora_inizio, fmt)
        t_end = datetime.strptime(ora_fine, fmt)
        slots = []
        while t_curr <= t_end:
            slots.append(t_curr.strftime(fmt))
            t_curr += timedelta(minutes=15)
        return slots

    def _mostra_messaggio(self, tipo, titolo, testo, bottoni=QMessageBox.StandardButton.Ok):
        """Metodo di utilità per creare QMessageBox applicando FONT_SERVIZI se disponibile."""
        box = style.nuovo_messaggio(self)
        box.setWindowTitle(titolo)
        box.setText(testo)
        box.setStandardButtons(bottoni)
        
        if tipo == "warning":
            box.setIcon(QMessageBox.Warning)
        elif tipo == "critical":
            box.setIcon(QMessageBox.Critical)
        elif tipo == "information":
            box.setIcon(QMessageBox.Information)
        elif tipo == "question":
            box.setIcon(QMessageBox.Question)

        if hasattr(style, "FONT_SERVIZI") and style.FONT_SERVIZI:
            box.setFont(style.FONT_SERVIZI)
            
        return box.exec()

    def _domanda_messaggio(self, titolo, testo):
        """Metodo di utilità per QMessageBox.question che restituisce direttamente il bottone premuto."""
        box = style.nuovo_messaggio(self)
        box.setWindowTitle(titolo)
        box.setText(testo)
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        
        if hasattr(style, "FONT_SERVIZI") and style.FONT_SERVIZI:
            box.setFont(style.FONT_SERVIZI)
            
        return box.exec()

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
        self.lbl_mese_anno = _EtichettaCalendario()
        if hasattr(style, "FONT_HEADER_CAL"):
            self.lbl_mese_anno.setFont(style.FONT_HEADER_CAL)
        if hasattr(style, "LBL_MESE_ANNO_STYLE"):
            self.lbl_mese_anno.setStyleSheet(style.LBL_MESE_ANNO_STYLE)
        self.lbl_mese_anno.setAlignment(Qt.AlignCenter)
        
        self.lbl_mese_anno.setCursor(Qt.PointingHandCursor)
        self.lbl_mese_anno.setToolTip("Clicca per aprire il calendario e selezionare una data")
        
        self.menu_calendario = QFrame(self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.menu_calendario.setObjectName("popupCalendarioSettimana")
        self.menu_calendario.setStyleSheet(
            "QFrame#popupCalendarioSettimana { background: white; border: 1px solid #D8CDB8; }"
        )
        layout_popup_calendario = QVBoxLayout(self.menu_calendario)
        layout_popup_calendario.setContentsMargins(0, 0, 0, 0)

        self.calendar_widget = QCalendarWidget(self.menu_calendario)
        self.calendar_widget.setGridVisible(False)
        self.calendar_widget.setHorizontalHeaderFormat(QCalendarWidget.NoHorizontalHeader)
        self.calendar_widget.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        
        self.calendar_widget.setMinimumSize(QSize(500, 400))
        self.calendar_widget.setFont(FONT_INPUT)
        if hasattr(style, "CALENDAR_POPUP_STYLE"):
            self.calendar_widget.setStyleSheet(style.CALENDAR_POPUP_STYLE)
        oggi = QDate.currentDate()
        self.calendar_widget.setDateRange(
            QDate(oggi.year() - 15, 1, 1),
            QDate(oggi.year(), 12, 31),
        )
        self.calendar_widget.setSelectedDate(oggi)

        from interfaccia.widgets_utili import integra_menu_anno, integra_menu_mesi
        integra_menu_anno(
            self.calendar_widget,
            anno_limite=oggi.year(),
            anno_minimo=oggi.year() - 15,
        )
        integra_menu_mesi(self.calendar_widget)

        layout_popup_calendario.addWidget(self.calendar_widget)

        self.lbl_mese_anno.cliccata.connect(self._mostra_calendario_popup)
        self.calendar_widget.clicked.connect(self._data_selezionata_da_popup)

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
        self.input_ricerca.setPlaceholderText("Scrivi il nome del cliente per andare alla sua riga...")
        if hasattr(style, "FONT_INPUT"):
            self.input_ricerca.setFont(style.FONT_INPUT)
        self.input_ricerca.textChanged.connect(self._cerca_cliente)
        search_layout.addWidget(self.input_ricerca)
        right_layout.addLayout(search_layout)

        # --- TABELLA AGENDA ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Ora", "Nome e Cognome", "Telefono", "Note", "Prezzo"])

        if hasattr(style, "TABELLA_STYLE"):
            self.table.setStyleSheet(style.TABELLA_STYLE)

        if hasattr(style, "FONT_TABELLA_AGENDA"):
            self.table.horizontalHeader().setFont(style.FONT_TABELLA_AGENDA)
        elif hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Fixed)

        # Nome e telefono restano larghi quanto il testo; le note prendono il resto.
        self.table.setColumnWidth(0, 75)
        self.table.setColumnWidth(1, 500)
        self.table.setColumnWidth(2, 290)
        self.table.setColumnWidth(4, 110)

        intestazione_righe = self.table.verticalHeader()
        intestazione_righe.setSectionResizeMode(QHeaderView.Fixed)
        intestazione_righe.setDefaultSectionSize(36)
        intestazione_righe.setMinimumSectionSize(36)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)

        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.MultiSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)
        self.table.cellClicked.connect(self.on_cell_clicked)

        # Un clic seleziona o deseleziona la riga.
        # Doppio clic su Note o Prezzo apre la finestra senza selezionare la riga.
        # Doppio clic su Ora, Nome o Telefono: modifica. Doppio clic su Prezzo: listino.
        self._toggle_riga = abilita_toggle_deseleziona_riga(
            self.table,
            riga_selezionabile=self._riga_occupata,
            on_double_click=self._apri_modifica_da_doppio_click,
            on_double_click_cella=self._doppio_click_cella,
            gruppo_righe=self._righe_stesso_appuntamento,
            dopo_selezione=self._segna_righe_selezionate,
            colonne_doppio_senza_selezione=(3, 4),
        )
        self.table.itemSelectionChanged.connect(self._segna_righe_selezionate)

        right_layout.addWidget(self.table)

        # --- BARRA AZIONI ---
        azioni_layout = QHBoxLayout()

        self.btn_aggiungi = QPushButton(" Aggiungi Appuntamento")
        self.btn_aggiungi.setIcon(QIcon("image/aggiungi.png"))
        self.btn_aggiungi.setIconSize(QSize(30, 30))
        self.btn_aggiungi.setFont(FONT_BUTTON)
        self.btn_aggiungi.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "BTN_CONFERMA"):
            self.btn_aggiungi.setStyleSheet(style.BTN_CONFERMA)
        self.btn_aggiungi.clicked.connect(self.nuovo_appuntamento_richiesto.emit)
        azioni_layout.addWidget(self.btn_aggiungi)

        self.btn_modifica = QPushButton(" Modifica Appuntamento")
        self.btn_modifica.setIcon(QIcon("image/modifica.ico"))
        self.btn_modifica.setIconSize(QSize(30, 30))
        self.btn_modifica.setFont(FONT_BUTTON)
        if hasattr(style, "BTN_MODIFICA_STYLE"):
            self.btn_modifica.setStyleSheet(style.BTN_MODIFICA_STYLE)
        self.btn_modifica.clicked.connect(self.modifica_appuntamento)
        azioni_layout.addWidget(self.btn_modifica)

        self.btn_elimina = QPushButton(" Elimina Appuntamento")
        self.btn_elimina.setIcon(QIcon("image/cestino.ico"))
        self.btn_elimina.setIconSize(QSize(30, 30))
        self.btn_elimina.setFont(FONT_BUTTON)
        if hasattr(style, "BTN_ELIMINA_STYLE"):
            self.btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        self.btn_elimina.clicked.connect(self.elimina_appuntamento)
        azioni_layout.addWidget(self.btn_elimina)

        right_layout.addLayout(azioni_layout)
        self._aggiorna_stato_pulsante_whatsapp()
        self.aggiorna_striscia_settimanale()
        self.filtra_appuntamenti()

    def _mostra_calendario_popup(self):
        self._aggiorno_calendario = True
        try:
            if self.data_selezionata_filtro:
                qdate_corrente = QDate.fromString(self.data_selezionata_filtro, "yyyy-MM-dd")
                if qdate_corrente.isValid():
                    self.calendar_widget.setSelectedDate(qdate_corrente)
        finally:
            self._aggiorno_calendario = False

        label_width = self.lbl_mese_anno.width()
        cal_width = 500
        shift_x = (label_width - cal_width) // 2

        punto_origine = self.lbl_mese_anno.mapToGlobal(QPoint(shift_x, self.lbl_mese_anno.height()))
        self.menu_calendario.adjustSize()
        self.menu_calendario.move(punto_origine)
        self.menu_calendario.show()
        self.menu_calendario.raise_()

    def _data_selezionata_da_popup(self, data=None):
        if getattr(self, "_aggiorno_calendario", False) or not self.menu_calendario.isVisible():
            return
        data_selezionata = data if isinstance(data, QDate) and data.isValid() else self.calendar_widget.selectedDate()
        str_data = data_selezionata.toString("yyyy-MM-dd")
        self.lunedicorrente = data_selezionata.addDays(-(data_selezionata.dayOfWeek() - 1))
        self.menu_calendario.close()
        self.seleziona_giorno_filtro(str_data)
        
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        pos_tabella = self.table.mapFromGlobal(event.globalPosition().toPoint())
        if not self.table.rect().contains(pos_tabella):
            self.table.clearSelection()

    def _giorno_selezionato(self):
        return QDate.fromString(self.data_selezionata_filtro or "", "yyyy-MM-dd")

    def _giorno_selezionato_passato(self):
        qdate = self._giorno_selezionato()
        return qdate.isValid() and qdate < QDate.currentDate()

    def _aggiorna_stato_pulsante_whatsapp(self):
        if not self.data_selezionata_filtro:
            return
        passato = self._giorno_selezionato_passato()
        self.btn_modifica.setEnabled(True)
        self.btn_elimina.setEnabled(True)
        self.btn_modifica.setToolTip("")
        self.btn_elimina.setToolTip("")
        self.btn_aggiungi.setEnabled(not passato)
        if passato:
            self.btn_aggiungi.setToolTip(
                "Non puoi aggiungere un appuntamento in un giorno precedente a oggi."
            )
        else:
            self.btn_aggiungi.setToolTip("")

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
            qdate_target = QDate.fromString(self.data_selezionata_filtro, "yyyy-MM-dd")
        else:
            qdate_target = self.lunedicorrente

        self.lbl_mese_anno.setText(
            f"{qdate_target.day()} {mesi_ita[qdate_target.month()-1]} {qdate_target.year()}"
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

            btn_giorno.clicked.connect(lambda checked, d=str_date: self.seleziona_giorno_filtro(d))
            self.days_layout.addWidget(btn_giorno)

        btn_next = QPushButton("▶")
        btn_next.setFixedSize(40, 80)
        btn_next.setCursor(Qt.PointingHandCursor)
        if hasattr(style, "NAV_BTN_STYLE"):
            btn_next.setStyleSheet(style.NAV_BTN_STYLE)
        btn_next.clicked.connect(self.settimana_successiva)
        self.days_layout.addWidget(btn_next)
        
        self._aggiorna_stato_pulsante_whatsapp()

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
        
        qdate_obj = QDate.fromString(data_str, "yyyy-MM-dd")
        if qdate_obj.isValid():
            self.data_cambiata.emit(qdate_obj)

    def imposta_dati(self, appuntamenti):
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

    def _giorno_del_cliente(self, testo):
        """Giorno da aprire per la ricerca: quello già in vista, altrimenti il primo da oggi in poi."""
        oggi = QDate.currentDate().toString("yyyy-MM-dd")
        altri = []
        for app in self.tutti_appuntamenti:
            cliente = str(app.get("cliente", "")).lower()
            telefono = str(app.get("telefono", "")).lower()
            if testo not in cliente and testo not in telefono:
                continue
            data = str(app.get("data_appuntamento", ""))
            if data < oggi:
                continue
            if data == self.data_selezionata_filtro:
                return data
            altri.append(data)
        if not altri:
            return None
        altri.sort()
        return altri[0]

    def _cerca_cliente(self):
        testo = self.input_ricerca.text().lower().strip()
        if not testo:
            giorno = self._giorno_prima_della_ricerca
            self._giorno_prima_della_ricerca = None
            if giorno and giorno != self.data_selezionata_filtro:
                self.seleziona_giorno_filtro(giorno)
            else:
                self.filtra_appuntamenti()
            self.table.clearSelection()
            self.table.scrollToTop()
            return
        if self._giorno_prima_della_ricerca is None:
            self._giorno_prima_della_ricerca = self.data_selezionata_filtro
        data = self._giorno_del_cliente(testo)
        if data and data != self.data_selezionata_filtro:
            self.seleziona_giorno_filtro(data)
            return
        self.filtra_appuntamenti()

    def _mostra_riga_ricercata(self, testo):
        if not testo:
            return
        for row in range(self.table.rowCount()):
            nome_item = self.table.item(row, 1)
            tel_item = self.table.item(row, 2)
            nome = nome_item.text().lower() if nome_item else ""
            telefono = tel_item.text().lower() if tel_item else ""
            if testo in nome or testo in telefono:
                self.table.selectRow(row)
                if nome_item is not None:
                    self.table.scrollToItem(
                        nome_item, QAbstractItemView.ScrollHint.PositionAtCenter
                    )
                return

    def _togli_locale(self, app_id):
        """Toglie un appuntamento dall'elenco già caricato, senza rileggere il database."""
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None and app_id is not None:
            finestra.togli_appuntamenti_locali([app_id], ridisegna=False)

    def _aggiorna_senza_selezione(self):
        """Dopo un'operazione le righe scelte non restano selezionate."""
        self.table.clearSelection()
        self.richiedi_aggiornamento.emit()

    def _ids_selezione(self):
        ids = []
        for indice in self.table.selectionModel().selectedRows():
            item = self.table.item(indice.row(), 0)
            app = item.data(Qt.UserRole) if item is not None else None
            if app and app.get("id") is not None and app.get("id") not in ids:
                ids.append(app.get("id"))
        return ids

    def _righe_stesso_appuntamento(self, row):
        """Tutti gli slot dello stesso appuntamento, così il click li prende insieme."""
        item = self.table.item(row, 0)
        app = item.data(Qt.UserRole) if item is not None else None
        if not app or app.get("id") is None:
            return [row]
        app_id = app.get("id")
        righe = []
        for riga in range(self.table.rowCount()):
            altro = self.table.item(riga, 0)
            dati = altro.data(Qt.UserRole) if altro is not None else None
            if dati and dati.get("id") == app_id:
                righe.append(riga)
        return righe or [row]

    def _ripristina_selezione(self, ids):
        if not ids:
            self._segna_righe_selezionate()
            return
        modello = self.table.selectionModel()
        modello.blockSignals(True)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            app = item.data(Qt.UserRole) if item is not None else None
            if app and app.get("id") in ids:
                modello.select(
                    self.table.model().index(row, 0),
                    QItemSelectionModel.Select | QItemSelectionModel.Rows,
                )
        modello.blockSignals(False)
        self._segna_righe_selezionate()

    def filtra_appuntamenti(self):
        testo_ricerca = self.input_ricerca.text().lower().strip()
        ids_prima = self._ids_selezione()

        app_del_giorno = [
            app for app in self.tutti_appuntamenti
            if str(app.get("data_appuntamento")) == self.data_selezionata_filtro
        ]

        mappa_orari = {}
        for app in app_del_giorno:
            try:
                ora_raw = str(app.get("ora_appuntamento", ""))
                parti = ora_raw.split(":")
                if len(parti) < 2:
                    continue
                ora_key = f"{parti[0].zfill(2)}:{parti[1].zfill(2)}"
                durata_minuti = int(app.get("durata_minuti") or 15)
                num_slots = max(1, durata_minuti // 15)

                fmt = "%H:%M"
                t_start = datetime.strptime(ora_key, fmt)
                for s in range(num_slots):
                    t_slot = (t_start + timedelta(minutes=15 * s)).strftime(fmt)
                    mappa_orari[t_slot] = app
            except (TypeError, ValueError):
                continue

        self.table.setRowCount(len(self.orari_slots))
        self.table.verticalHeader().setDefaultSectionSize(36)

        colore_libero = QColor(style.COLOR_SAGE)
        testo_libero = QColor(style.COLOR_SAGE_TEXT)
        colore_occupato = QColor(style.COLOR_BLUSH)
        testo_occupato = QColor(style.COLOR_BLUSH_TEXT)
        font_riga = QFont(getattr(style, "FONT_TABELLA_AGENDA", style.FONT_INPUT))
        font_ora = QFont(font_riga)
        font_ora.setBold(True)

        for row_idx, ora_slot in enumerate(self.orari_slots):
            item_ora = QTableWidgetItem(ora_slot)
            item_ora.setTextAlignment(Qt.AlignCenter)
            item_ora.setFont(font_ora)

            item_nome = QTableWidgetItem("")
            item_tel = QTableWidgetItem("")
            item_note = QTableWidgetItem("")
            item_prezzo = QTableWidgetItem("")

            if ora_slot in mappa_orari:
                app = mappa_orari[ora_slot]
                cliente = str(app.get("cliente", ""))
                telefono = str(app.get("telefono", ""))
                note = self._ultima_nota(app.get("note", ""))
                
                valore_prezzo = app.get("prezzi")
                if valore_prezzo is not None and str(valore_prezzo).strip() != "":
                    prezzo_pulito = str(valore_prezzo).replace("€", "").replace(",", ".").strip()
                    try:
                        numero = float(prezzo_pulito)
                        if numero > 0:
                            prezzo = f"{numero:.2f} €"
                        else:
                            prezzo = ""
                    except ValueError:
                        prezzo = ""
                else:
                    prezzo = ""

                item_nome.setText(cliente)
                item_tel.setText(telefono)
                item_note.setText(note)
                item_note.setToolTip(str(app.get("note") or ""))
                item_prezzo.setText(prezzo)

                item_ora.setData(Qt.UserRole, app)

                for item in (item_ora, item_nome, item_tel, item_note, item_prezzo):
                    item.setBackground(colore_occupato)
                    item.setForeground(testo_occupato)
                    item.setFont(font_riga)
                item_ora.setFont(font_ora)
            else:
                item_ora.setData(Qt.UserRole, None)
                item_prezzo.setText("")

                for item in (item_ora, item_nome, item_tel, item_note, item_prezzo):
                    item.setBackground(colore_libero)
                    item.setForeground(testo_libero)
                    item.setFont(font_riga)
                item_ora.setFont(font_ora)

            self.table.setItem(row_idx, 0, item_ora)
            self.table.setItem(row_idx, 1, item_nome)
            self.table.setItem(row_idx, 2, item_tel)
            self.table.setItem(row_idx, 3, item_note)
            self.table.setItem(row_idx, 4, item_prezzo)

        if testo_ricerca:
            self._mostra_riga_ricercata(testo_ricerca)
        else:
            self._ripristina_selezione(ids_prima)

    def _ultima_nota(self, testo):
        """In agenda si vede per intero solo l'ultima nota scritta."""
        righe = [riga.strip() for riga in str(testo or "").splitlines() if riga.strip()]
        if not righe:
            return ""
        return righe[-1]

    def _riga_occupata(self, row):
        item = self.table.item(row, 0)
        return item is not None and item.data(Qt.UserRole) is not None

    def _segna_righe_selezionate(self):
        """Segna le righe scelte. Le altre restano coi colori di sempre."""
        scelte = {indice.row() for indice in self.table.selectionModel().selectedRows()}
        for row in range(self.table.rowCount()):
            if row in scelte:
                colore = QColor("#E4C98A")
            elif self._riga_occupata(row):
                colore = QColor(style.COLOR_BLUSH)
            else:
                colore = QColor(style.COLOR_SAGE)
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item is not None:
                    item.setBackground(colore)

    def _appuntamenti_selezionati(self):
        """Appuntamenti delle righe scelte, una sola volta anche se durano più slot."""
        trovati = []
        visti = set()
        for indice in self.table.selectionModel().selectedRows():
            item = self.table.item(indice.row(), 0)
            app = item.data(Qt.UserRole) if item is not None else None
            if not app:
                continue
            app_id = app.get("id")
            if app_id in visti:
                continue
            visti.add(app_id)
            trovati.append(app)
        return trovati

    def _doppio_click_cella(self, row, column):
        """Doppio clic sulla colonna Prezzo: apre il listino. Altrimenti False,
        e il doppio clic apre la modifica dell'appuntamento."""
        if column != 4:
            return False
        item_riferimento = self.table.item(row, 0)
        if not item_riferimento:
            return False
        app_data = item_riferimento.data(Qt.UserRole)
        if not app_data:
            return False
        self._apri_listino_prezzi(app_data)
        return True

    def on_cell_clicked(self, row, column):
        item_riferimento = self.table.item(row, 0)
        if not item_riferimento:
            return

        if self._giorno_selezionato_passato():
            return

        app_data = item_riferimento.data(Qt.UserRole)
        ora_slot = item_riferimento.text()

        # Slot libero: un clic prepara il nuovo appuntamento con quest'ora.
        # La riga occupata la seleziona o deseleziona il filtro sul clic.
        if app_data is None:
            self.orario_selezionato_esterno.emit(ora_slot)

    def on_cell_double_clicked(self, row, column):
        if self._doppio_click_cella(row, column):
            return
        item_riferimento = self.table.item(row, 0)
        if not item_riferimento or item_riferimento.data(Qt.UserRole) is None:
            return
        self._apri_modifica_da_doppio_click(row)

    def _apri_modifica_da_doppio_click(self, row):
        """Apre la modifica dello slot occupato (Ora, Nome, Telefono, Note)."""
        item_riferimento = self.table.item(row, 0)
        if not item_riferimento:
            return
        app_data = item_riferimento.data(Qt.UserRole)
        if not app_data:
            return
        dialog = DialogModificaAppuntamento(app_data, parent=self)
        esito = dialog.exec()
        self.table.clearSelection()
        if esito and not getattr(dialog, "_agenda_aggiornata", False):
            self.richiedi_aggiornamento.emit()
        if esito:
            self._richiedi_coda_whatsapp()

    def _apri_listino_prezzi(self, app_data):
        dialog = DialogSelezioneServizi(
            parent=self,
            servizi_selezionati=app_data.get("servizi_selezionati"),
        )
        esito = dialog.exec()
        self.table.clearSelection()
        if not esito:
            return
        nuovo_prezzo = dialog.get_prezzo_finale()
        app_id = app_data.get("id")
        try:
            servizi = dialog.get_servizi_selezionati()
            db.aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo, servizi)
            from interfaccia.widgets_utili import finestra_principale

            finestra = finestra_principale(self)
            if finestra is not None:
                finestra.unisci_appuntamento_locale({
                    "id": app_id,
                    "prezzi": nuovo_prezzo,
                    "servizi_selezionati": servizi,
                }, ridisegna=False)
            self.richiedi_aggiornamento.emit()
        except Exception as e:
            self._mostra_messaggio("critical", "Errore", f"Impossibile aggiornare il prezzo:\n{e}")

    def gestisci_pagamento(self, row, app_data):
        self._apri_listino_prezzi(app_data)

    def modifica_appuntamento(self):
        selezionati = self._appuntamenti_selezionati()

        if not selezionati:
            self._mostra_messaggio("warning", "Attenzione", "Seleziona un appuntamento da modificare.")
            return

        if len(selezionati) > 1:
            self._mostra_messaggio("warning", "Attenzione", "Puoi modificare un solo appuntamento alla volta.")
            return

        dialog = DialogModificaAppuntamento(selezionati[0], parent=self)
        if dialog.exec():
            if getattr(dialog, "_agenda_aggiornata", False):
                self.table.clearSelection()
            else:
                self._aggiorna_senza_selezione()
            self._richiedi_coda_whatsapp()

    def elimina_appuntamento(self):
        if not self.table.selectionModel().selectedRows():
            self._mostra_messaggio("warning", "Attenzione", "Seleziona prima uno slot dalla tabella!")
            return

        selezionati = self._appuntamenti_selezionati()
        if not selezionati:
            self._mostra_messaggio("information", "Slot Libero", "Lo slot selezionato è già libero!")
            return

        if len(selezionati) == 1:
            domanda = "Sei sicuro di voler eliminare l'appuntamento di '{nome}'?".format(
                nome=selezionati[0].get("cliente", "")
            )
        else:
            nomi = "\n".join(str(app.get("cliente", "")) for app in selezionati)
            domanda = "Sei sicuro di voler eliminare {n} appuntamenti?\n{nomi}".format(
                n=len(selezionati), nomi=nomi
            )
        if self._domanda_messaggio("Conferma Eliminazione", domanda) != QMessageBox.Yes:
            return

        passati = []
        futuri = []
        for app in selezionati:
            data_q = _data_messaggio(app.get("data_appuntamento"))
            if data_q < QDate.currentDate():
                passati.append(app)
            else:
                futuri.append((app, data_q))

        try:
            for app in passati:
                db.delete_appuntamento(app["id"])
                self._togli_locale(app["id"])
        except Exception as e:
            self._mostra_messaggio(
                "critical",
                "Errore Eliminazione",
                f"Errore durante la cancellazione:\n{e}",
            )
            self._aggiorna_senza_selezione()
            return

        if not futuri:
            self._aggiorna_senza_selezione()
            return

        self._accoda_annullamenti_futuri(futuri)

    def _accoda_annullamenti_futuri(self, futuri):
        from appuntamenti.nuovo_appuntamento import testo_promemoria_whatsapp

        for app, data_q in futuri:
            cliente = str(app.get("cliente", ""))
            telefono = str(app.get("telefono", "")).strip()
            ora_testo = str(app.get("ora_appuntamento", ""))[:5]
            operatore = str(app.get("operatore") or self.operatore_nome)
            testo = testo_promemoria_whatsapp(
                cliente, ora_testo, data_q, operatore, annullato=True,
            )
            try:
                db.delete_appuntamento(
                    app["id"], telefono_whatsapp=telefono, messaggio_whatsapp=testo
                )
                self._togli_locale(app["id"])
            except Exception as e:
                self._mostra_messaggio(
                    "critical", "Errore Eliminazione",
                    f"Errore durante la cancellazione e l'accodamento del messaggio:\n{e}"
                )
                self._aggiorna_senza_selezione()
                return

        self._aggiorna_senza_selezione()
        self._richiedi_coda_whatsapp()

    def _richiedi_coda_whatsapp(self):
        """Parte dopo che il dialogo è chiuso, come per aggiungi, modifica ed elimina."""
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        richiedi_coda = getattr(finestra, "richiedi_invio_coda_whatsapp", None)
        if richiedi_coda is not None:
            richiedi_coda()
