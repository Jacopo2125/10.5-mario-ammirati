# tabella_operatore.py
from datetime import datetime, timedelta, date
import os
import time
import urllib.parse
from playwright.sync_api import sync_playwright
from style import FONT_INPUT, FONT_BUTTON
from PySide6.QtCore import QDate, Qt, Signal, QSize, QPoint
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
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidgetAction,
)

import style
import db
from dialogs import DialogNuovoAppuntamento
from widgets_utili import SettimanaWidget
from modifica_appuntamento import DialogModificaAppuntamento
from servizio import DialogSelezioneServizi
from PySide6.QtGui import QIcon
from PySide6.QtCore import QSize

class TabellaSingoloOperatoreWidget(QFrame):
    """Widget agenda a slot orari da 15 minuti per un singolo operatore."""

    richiedi_aggiornamento = Signal()
    
    # Segnale per comunicare il cambio data verso l'esterno
    data_cambiata = Signal(QDate)
    
    # ➕ SEGNALE AGGIUNTIVO PER COMUNICARE L'ORARIO SELEZIONATO VERSO L'ESTERNO (es. form laterale)
    orario_selezionato_esterno = Signal(str)

    def __init__(self, operatore_nome, parent=None):
        super().__init__(parent)
        self.operatore_nome = operatore_nome
        self.tutti_appuntamenti = []
        self.data_selezionata_filtro = QDate.currentDate().toString("yyyy-MM-dd")
        self.lunedicorrente = QDate.currentDate().addDays(
            -(QDate.currentDate().dayOfWeek() - 1)
        )
        
        self.orari_slots = self._genera_orari_15min("08:00", "20:00")
        self.init_ui()

    def _genera_orari_15min(self, ora_inizio, ora_fine):
        fmt = "%H:%M"
        t_curr = datetime.strptime(ora_inizio, fmt)
        t_end = datetime.strptime(ora_fine, fmt)
        slots = []
        while t_curr < t_end:
            slots.append(t_curr.strftime(fmt))
            t_curr += timedelta(minutes=15)
        return slots

    def _mostra_messaggio(self, tipo, titolo, testo, bottoni=QMessageBox.StandardButton.Ok):
        """Metodo di utilità per creare QMessageBox applicando FONT_SERVIZI se disponibile."""
        box = QMessageBox(self)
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
        box = QMessageBox(self)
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
        self.lbl_mese_anno = QLabel()
        if hasattr(style, "FONT_HEADER_CAL"):
            self.lbl_mese_anno.setFont(style.FONT_HEADER_CAL)
        if hasattr(style, "LBL_MESE_ANNO_STYLE"):
            self.lbl_mese_anno.setStyleSheet(style.LBL_MESE_ANNO_STYLE)
        self.lbl_mese_anno.setAlignment(Qt.AlignCenter)
        
        self.lbl_mese_anno.setCursor(Qt.PointingHandCursor)
        self.lbl_mese_anno.setToolTip("Clicca per aprire il calendario e selezionare una data")
        
        self.menu_calendario = QMenu(self)
        
        self.calendar_widget = QCalendarWidget()
        self.calendar_widget.setGridVisible(False)
        self.calendar_widget.setHorizontalHeaderFormat(QCalendarWidget.NoHorizontalHeader)
        self.calendar_widget.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        
        self.calendar_widget.setMinimumSize(QSize(500, 400))
        self.calendar_widget.setFont(FONT_INPUT)
        if hasattr(style, "CALENDAR_POPUP_STYLE"):
            self.calendar_widget.setStyleSheet(style.CALENDAR_POPUP_STYLE)
        self.calendar_widget.setDateRange(QDate(1990, 1, 1), QDate(2499, 12, 31))
        
        oggi = QDate.currentDate()
        self.calendar_widget.setSelectedDate(oggi)

        action_calendar = QWidgetAction(self.menu_calendario)
        action_calendar.setDefaultWidget(self.calendar_widget)
        self.menu_calendario.addAction(action_calendar)

        self.lbl_mese_anno.mousePressEvent = self._mostra_calendario_popup
        self.calendar_widget.selectionChanged.connect(self._data_selezionata_da_popup)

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

        # --- TABELLA AGENDA ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Ora", "Nome e Cognome", "Telefono", "Note", "Prezzo"])

        if hasattr(style, "TABELLA_STYLE"):
            self.table.setStyleSheet(style.TABELLA_STYLE)

        if hasattr(style, "FONT_FORM"):
            self.table.horizontalHeader().setFont(style.FONT_FORM)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        
        self.table.setColumnWidth(0, 65)
        self.table.setColumnWidth(1, 220)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(4, 110)

        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.MultiSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        
        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)
        self.table.cellClicked.connect(self.on_cell_clicked)

        right_layout.addWidget(self.table)

        # --- BARRA AZIONI ---
        azioni_layout = QHBoxLayout()

        btn_modifica = QPushButton(" Modifica Appuntamento")
        btn_modifica.setIcon(QIcon("image/modifica.ico"))
        btn_modifica.setIconSize(QSize(30, 30)) 
        btn_modifica.setFont(FONT_BUTTON)  
        if hasattr(style, "BTN_MODIFICA_STYLE"):
            btn_modifica.setStyleSheet(style.BTN_MODIFICA_STYLE)
        btn_modifica.clicked.connect(self.modifica_appuntamento)
        azioni_layout.addWidget(btn_modifica)

        btn_elimina = QPushButton(" Elimina Appuntamento")
        btn_elimina.setIcon(QIcon("image/cestino.ico"))
        btn_elimina.setIconSize(QSize(30, 30)) 
        btn_elimina.setFont(FONT_BUTTON)  
        if hasattr(style, "BTN_ELIMINA_STYLE"):
            btn_elimina.setStyleSheet(style.BTN_ELIMINA_STYLE)
        btn_elimina.clicked.connect(self.elimina_appuntamento)
        azioni_layout.addWidget(btn_elimina)

        self.btn_whatsapp = QPushButton(" Invia Promemoria")
        self.btn_whatsapp.setIcon(QIcon("image/whastapp.ico"))
        self.btn_whatsapp.setIconSize(QSize(30, 30))  # Regola qui la grandezza
        self.btn_whatsapp.setFont(FONT_BUTTON)  
        if hasattr(style, "BTN_MESSAGGIO_STYLE"):
            self.btn_whatsapp.setStyleSheet(style.BTN_MESSAGGIO_STYLE)
        self.btn_whatsapp.clicked.connect(self.invia_promemoria_giornalieri)
        azioni_layout.addWidget(self.btn_whatsapp)

        right_layout.addLayout(azioni_layout)
        self._aggiorna_stato_pulsante_whatsapp()

    def _mostra_calendario_popup(self, event):
        if self.data_selezionata_filtro:
            qdate_corrente = QDate.fromString(self.data_selezionata_filtro, "yyyy-MM-dd")
            if qdate_corrente.isValid():
                self.calendar_widget.setSelectedDate(qdate_corrente)
                
        label_width = self.lbl_mese_anno.width()
        cal_width = 500  
        shift_x = (label_width - cal_width) // 2

        punto_origine = self.lbl_mese_anno.mapToGlobal(QPoint(shift_x, self.lbl_mese_anno.height()))
        self.menu_calendario.exec(punto_origine)

    def _data_selezionata_da_popup(self):
        data_selezionata = self.calendar_widget.selectedDate()
        str_data = data_selezionata.toString("yyyy-MM-dd")
        self.lunedicorrente = data_selezionata.addDays(-(data_selezionata.dayOfWeek() - 1))
        self.menu_calendario.close()
        self.seleziona_giorno_filtro(str_data)
        
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        pos_tabella = self.table.mapFromGlobal(event.globalPosition().toPoint())
        if not self.table.rect().contains(pos_tabella):
            self.table.clearSelection()

    def _aggiorna_stato_pulsante_whatsapp(self):
        if not self.data_selezionata_filtro:
            return
        try:
            data_sel_obj = datetime.strptime(self.data_selezionata_filtro, "%Y-%m-%d").date()
            oggi = date.today()
            if data_sel_obj < oggi:
                self.btn_whatsapp.setEnabled(False)
                self.btn_whatsapp.setToolTip("Non è possibile inviare promemoria per i giorni passati.")
            else:
                self.btn_whatsapp.setEnabled(True)
                self.btn_whatsapp.setToolTip("Invia promemoria WhatsApp")
        except Exception:
            pass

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

        colore_libero = QColor("#d4edda")
        testo_libero = QColor("#155724")
        colore_occupato = QColor("#f8d7da")
        testo_occupato = QColor("#721c24")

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
                cliente = str(app.get("cliente", ""))
                telefono = str(app.get("telefono", ""))
                note = str(app.get("note", ""))
                
                valore_prezzo = app.get("prezzi")
                if valore_prezzo is not None and str(valore_prezzo).strip() != "":
                    prezzo_pulito = str(valore_prezzo).replace("€", "").strip()
                    try:
                        if float(prezzo_pulito) > 0:
                            prezzo = f"{prezzo_pulito} €"
                        else:
                            prezzo = ""
                    except ValueError:
                        prezzo = ""
                else:
                    prezzo = ""

                match_ricerca = False
                if testo_ricerca and (testo_ricerca in cliente.lower() or testo_ricerca in telefono.lower()):
                    match_ricerca = True

                item_nome.setText(f"🔍⭐ {cliente}" if match_ricerca else cliente)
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
        if column == 4:
            item_riferimento_prezzo = self.table.item(row, 0)
            if not item_riferimento_prezzo or item_riferimento_prezzo.data(Qt.UserRole) is None:
                return
            
            app_data = item_riferimento_prezzo.data(Qt.UserRole)
            dialog = DialogSelezioneServizi(parent=self)
            if dialog.exec():
                nuovo_prezzo = dialog.get_prezzo_finale()
                app_id = app_data.get("id")
                try:
                    db.aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo)
                    self.richiedi_aggiornamento.emit()
                except Exception as e:
                    self._mostra_messaggio("critical", "Errore", f"Impossibile aggiornare il prezzo:\n{e}")
            return

        item_riferimento = self.table.item(row, 0)
        if not item_riferimento:
            return

        # ➕ EMETTE ANCHE L'ORARIO VERSO L'ESTERNO QUANDO CLICCHI SULLA RIGA DELLA TABELLA
        ora_slot = item_riferimento.text()
        self.orario_selezionato_esterno.emit(ora_slot)

        gia_selezionata = item_riferimento.isSelected()
        nuovo_stato = not gia_selezionata

        self.table.blockSignals(True)
        for c in range(self.table.columnCount()):  
            cell_item = self.table.item(row, c)
            if cell_item:
                cell_item.setSelected(nuovo_stato)
        self.table.blockSignals(False)

    def on_cell_double_clicked(self, row, column):
        item_riferimento = self.table.item(row, 0)
        if not item_riferimento:
            return

        app_data = item_riferimento.data(Qt.UserRole)
        ora_slot = item_riferimento.text()

        # Emette l'orario anche sul doppio clic
        self.orario_selezionato_esterno.emit(ora_slot)

        # Se lo slot è libero, apre direttamente il dialogo per il nuovo appuntamento
        if app_data is None:
            dialog = DialogNuovoAppuntamento(
                operatore=self.operatore_nome,
                data=self.data_selezionata_filtro,
                ora=ora_slot,
                parent=self
            )
            if dialog.exec():
                self.richiedi_aggiornamento.emit()
            return

        # Se lo slot è occupato, seleziona la riga e apre direttamente la modifica
        self.table.blockSignals(True)
        self.table.clearSelection()
        for c in range(self.table.columnCount()):
            cell_item = self.table.item(row, c)
            if cell_item:
                cell_item.setSelected(True)
        self.table.blockSignals(False)
        
        dialog = DialogModificaAppuntamento(app_data, parent=self)
        if dialog.exec():
            self.richiedi_aggiornamento.emit()

    def gestisci_pagamento(self, row, app_data):
        dialog = DialogSelezioneServizi(parent=self)
        if dialog.exec():
            nuovo_prezzo = dialog.get_prezzo_finale()
            app_id = app_data.get("id")
            try:
                db.aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo)
                self.richiedi_aggiornamento.emit()
            except Exception as e:
                self._mostra_messaggio("critical", "Errore", f"Impossibile aggiornare il prezzo:\n{e}")

    def modifica_appuntamento(self):
        selected_rows = self.table.selectionModel().selectedRows()
        num_selezionate = len(selected_rows)

        if num_selezionate == 0:
            self._mostra_messaggio("warning", "Attenzione", "Seleziona un appuntamento da modificare.")
            return

        if num_selezionate > 1:
            self._mostra_messaggio("warning", "Attenzione", "Puoi modificare un solo appuntamento alla volta.")
            return

        selected_row = selected_rows[0].row()
        item_riferimento = self.table.item(selected_row, 0)
        
        if not item_riferimento:
            self._mostra_messaggio("warning", "Attenzione", "Riga selezionata non valida.")
            return

        app_data = item_riferimento.data(Qt.UserRole)
        if not app_data:
            self._mostra_messaggio("warning", "Attenzione", "Lo slot selezionato è libero. Scegli un appuntamento esistente.")
            return

        dialog = DialogModificaAppuntamento(app_data, parent=self)
        if dialog.exec():
            self.richiedi_aggiornamento.emit()

    def elimina_appuntamento(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            self._mostra_messaggio("warning", "Attenzione", "Seleziona prima uno slot dalla tabella!")
            return

        app_data = self.table.item(selected_row, 0).data(Qt.UserRole)
        if not app_data:
            self._mostra_messaggio("information", "Slot Libero", "Lo slot selezionato è già libero!")
            return

        app_id = app_data["id"]
        cliente = app_data["cliente"]

        conferma = self._domanda_messaggio(
            "Conferma Eliminazione",
            f"Sei sicuro di voler eliminare l'appuntamento di '{cliente}'?"
        )

        if conferma == QMessageBox.Yes:
            try:
                db.delete_appuntamento(app_id)
                self.richiedi_aggiornamento.emit()
            except Exception as e:
                self._mostra_messaggio("critical", "Errore Eliminazione", f"Errore durante la cancellazione:\n{e}")
    
    def invia_promemoria_giornalieri(self):
        items_selezionati = self.table.selectedItems()
        if not items_selezionati:
            self._mostra_messaggio("warning", "Nessuna Selezione", "Seleziona prima gli appuntamenti dalla tabella.")
            return

        righe_uniche = sorted(list(set(item.row() for item in items_selezionati)))
        app_selezionati = []
        for riga in righe_uniche:
            item_ora = self.table.item(riga, 0)
            if item_ora:
                app_data = item_ora.data(Qt.UserRole)
                if app_data and app_data not in app_selezionati:
                    app_selezionati.append(app_data)

        if not app_selezionati:
            self._mostra_messaggio("warning", "Nessun Appuntamento", "Le righe selezionate non contengono appuntamenti validi.")
            return

        conferma = self._domanda_messaggio(
            "Invio Promemoria WhatsApp",
            f"Stai per inviare i promemoria automatici via WhatsApp a {len(app_selezionati)} clienti. Desideri procedere?"
        )

        if conferma != QMessageBox.Yes:
            return

        user_data_dir = os.path.join(os.getcwd(), "whatsapp_session")

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch_persistent_context(
                    user_data_dir=user_data_dir,
                    headless=False,  
                    args=["--start-maximized"]
                )
                
                page = browser.pages[0] if browser.pages else browser.new_page()

                for app in app_selezionati:
                    telefono = str(app.get("telefono", "")).strip()
                    cliente = str(app.get("cliente", "Cliente"))
                    ora_str = str(app.get("ora_appuntamento", ""))[:5]
                    data_val = app.get("data_appuntamento", "")

                    if not telefono:
                        continue

                    saluto = "Buongiorno"
                    if ora_str:
                        try:
                            ora_int = int(ora_str.split(":")[0])
                            if ora_int >= 13:
                                saluto = "Buonasera"
                        except Exception:
                            pass

                    obj_data = None
                    if isinstance(data_val, str):
                        data_str = data_val.strip()
                        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%Y"):
                            try:
                                obj_data = datetime.strptime(data_str, fmt)
                                break
                            except ValueError:
                                continue
                    elif hasattr(data_val, "toPyDate"): 
                        obj_data = datetime.combine(data_val.toPyDate(), datetime.min.time())
                    elif hasattr(data_val, "year"): 
                        obj_data = datetime(data_val.year, data_val.month, data_val.day)

                    if obj_data:
                        giorni_settimana = {
                            0: "lunedì", 1: "martedì", 2: "mercoledì", 
                            3: "giovedì", 4: "venerdì", 5: "sabato", 6: "domenica"
                        }
                        mesi = {
                            1: "gennaio", 2: "febbraio", 3: "marzo", 4: "aprile", 
                            5: "maggio", 6: "giugno", 7: "luglio", 8: "agosto", 
                            9: "settembre", 10: "ottobre", 11: "novembre", 12: "dicembre"
                        }
                        nome_giorno = giorni_settimana[obj_data.weekday()]
                        giorno_num = obj_data.day
                        nome_mese = mesi[obj_data.month]
                        anno = obj_data.year

                        data_formattata = f"{nome_giorno} {giorno_num} {nome_mese} {anno}"
                    else:
                        data_formattata = str(data_val)

                    num_pulito = "".join(filter(str.isdigit, telefono))
                    if not num_pulito.startswith("39") and len(num_pulito) == 10:
                        num_pulito = "39" + num_pulito

                    testo_messaggio = (
                        f"{saluto} {cliente}! Ti ricordiamo il tuo appuntamento con {self.operatore_nome} "
                        f"previsto per {data_formattata} alle ore {ora_str}. Ti aspettiamo!"
                    )

                    url_whatsapp = f"https://web.whatsapp.com/send?phone={num_pulito}&text={urllib.parse.quote(testo_messaggio)}"

                    try:
                        page.goto(url_whatsapp, timeout=60000)

                        chat_box_selector = "div[contenteditable='true'][data-tab='10']"
                        try:
                            page.locator(chat_box_selector).wait_for(state="visible", timeout=20000)
                            page.locator(chat_box_selector).click()
                        except Exception:
                            pass

                        time.sleep(2)
                        page.keyboard.press("Enter")

                        send_button_selector = "span[data-icon='send']"
                        try:
                            if page.locator(send_button_selector).is_visible(timeout=3000):
                                page.locator(send_button_selector).click()
                        except Exception:
                            pass
                        
                        time.sleep(3)

                    except Exception as ex:
                        print(f"Errore durante l'invio a {cliente}: {ex}")

                browser.close()

            self._mostra_messaggio("information", "Completato", "Tutti i promemoria WhatsApp sono stati inviati automaticamente con successo!")

        except Exception as e:
            # 🛠️ CORRETTO: Passati i 3 parametri richiesti (tipo, titolo, testo)
            self._mostra_messaggio("critical", "Errore Playwright", f"Si è verificato un errore nell'avvio del browser:\n{e}")