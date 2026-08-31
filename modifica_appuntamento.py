from datetime import datetime, timedelta
from PySide6.QtCore import QDate, QSize, QStringListModel, Qt, QTime
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCalendarWidget,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QListWidget,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QHBoxLayout,
    QWidgetAction,
    QLabel,
    QLineEdit,
    QRadioButton,
    QButtonGroup,
    QWidget,
)

import db
import style
from style import FONT_FORM, FONT_INPUT,FONT_BUTTON


class DialogModificaAppuntamento(QDialog):
    """Finestra di dialogo pop-up per modificare un appuntamento esistente."""

    def __init__(self, dati_appuntamento, parent=None):
        super().__init__(parent)
        self.setWindowTitle("✏️ Modifica Appuntamento")
        self.setFixedSize(1000, 690)  
        
        self.dati = dati_appuntamento
        self.init_ui()
        self.aggiorna_autocompletamento()
        self.aggiorna_orari_disponibili()

    def init_ui(self):
        form_layout = QVBoxLayout()
        self.setLayout(form_layout)

        # --- TITOLO ---
        title_label = QLabel("Modifica Appuntamento")
        title_label.setFont(style.FONT_TITLE)
        form_layout.addWidget(title_label)

        # --- NOME CLIENTE ---
        lbl_cliente = QLabel("Nome e Cognome:")
        lbl_cliente.setFont(FONT_FORM)
        form_layout.addWidget(lbl_cliente)

        self.input_cliente = QLineEdit(self.dati.get("cliente", ""))
        self.input_cliente.setFont(FONT_INPUT)
        self.input_cliente.setPlaceholderText("es. Mario Rossi")

        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.input_cliente.setCompleter(self.completer)

        self.completer.activated.connect(self._on_cliente_selezionato)
        self.input_cliente.editingFinished.connect(self._auto_compila_telefono)

        form_layout.addWidget(self.input_cliente)

        # --- TELEFONO ---
        lbl_telefono = QLabel("Telefono:")
        lbl_telefono.setFont(FONT_FORM)
        form_layout.addWidget(lbl_telefono)

        self.input_telefono = QLineEdit(str(self.dati.get("telefono", "")))
        self.input_telefono.setFont(FONT_INPUT)
        self.input_telefono.setPlaceholderText("es. 333 123 4567")
        form_layout.addWidget(self.input_telefono)

        # --- DATA ---
        lbl_data = QLabel("Data Appuntamento:")
        lbl_data.setFont(FONT_FORM)
        form_layout.addWidget(lbl_data)

        self.input_data = QDateEdit()
        self.input_data.setFont(FONT_INPUT)
        self.input_data.setDisplayFormat("dd/MM/yyyy")
        self.input_data.setCalendarPopup(True)
        self.input_data.lineEdit().setReadOnly(True)

        self.input_data.setStyleSheet("""
            QDateEdit::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 30px;
                border-left-width: 1px;
                border-left-color: #dcdcdc;
                border-left-style: solid;
            }
            QDateEdit::down-arrow {
                image: url('image/calendario.png');
                width: 63px;
                height: 63px;
            }
        """)

        qdate = QDate.fromString(str(self.dati.get("data_appuntamento")), "yyyy-MM-dd")
        if qdate.isValid():
            self.input_data.setDate(qdate)
        else:
            self.input_data.setDate(QDate.currentDate())

        calendar = self.input_data.calendarWidget()
        calendar.setMinimumSize(QSize(500, 400))
        calendar.setFont(FONT_INPUT)
        calendar.setStyleSheet(style.CALENDAR_POPUP_STYLE)
        calendar.setDateRange(QDate(1990, 1, 1), QDate(2499, 12, 31))

        self._integra_menu_anno(calendar, self.input_data.date().year())
        form_layout.addWidget(self.input_data)
        
        self.input_data.dateChanged.connect(self.aggiorna_orari_disponibili)
        calendar.selectionChanged.connect(self.aggiorna_orari_disponibili)
        calendar.clicked.connect(self.aggiorna_orari_disponibili)
        calendar.currentPageChanged.connect(lambda y, m: self.aggiorna_orari_disponibili())

        # --- ORA ---
        lbl_ora = QLabel("Ora Appuntamento:")
        lbl_ora.setFont(FONT_FORM)
        form_layout.addWidget(lbl_ora)

        self.combo_ora = QComboBox()
        self.combo_ora.setFont(FONT_INPUT)
        
        # Forza il menu a tendina a rispettare i limiti dello schermo/finestra
        self.combo_ora.setMaxVisibleItems(9)
        view = self.combo_ora.view()
        if view and view.window():
            view.window().setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)

        self.combo_ora.setStyleSheet("""
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 30px;
                border-left-width: 1px;
                border-left-color: #dcdcdc;
                border-left-style: solid;
            }
            QComboBox::down-arrow {
                image: url('image/orologio.png');
                width: 33px;
                height: 33px;
            }
        """)
        form_layout.addWidget(self.combo_ora)

        # --- OPERATORE / PARRUCCHIERE ---
        lbl_operatore = QLabel("Operatore / Parrucchiere:")
        lbl_operatore.setFont(FONT_FORM)
        form_layout.addWidget(lbl_operatore)

        layout_operatori = QHBoxLayout()
        self.radio_mario = QRadioButton("Mario")
        self.radio_mario.setFont(FONT_INPUT)
        self.radio_daniela = QRadioButton("Daniela")
        self.radio_daniela.setFont(FONT_INPUT)
        
        self.group_operatori = QButtonGroup(self)
        self.group_operatori.addButton(self.radio_mario)
        self.group_operatori.addButton(self.radio_daniela)
        
        self.group_operatori.buttonClicked.connect(self.aggiorna_orari_disponibili)
        
        layout_operatori.addWidget(self.radio_mario)
        layout_operatori.addWidget(self.radio_daniela)
        layout_operatori.addStretch()
        form_layout.addLayout(layout_operatori)
        
        operatore_attuale = self.dati.get("operatore", "Mario")
        if operatore_attuale.lower() == "daniela":
            self.radio_daniela.setChecked(True)
        else:
            self.radio_mario.setChecked(True)

        # --- NOTE ---
        lbl_note = QLabel("Note Cliente:")
        lbl_note.setFont(FONT_FORM)
        form_layout.addWidget(lbl_note)

        self.input_note = QTextEdit()
        self.input_note.setFont(FONT_INPUT)
        self.input_note.setPlainText(str(self.dati.get("note", "")))
        self.input_note.setMaximumHeight(1000)
        form_layout.addWidget(self.input_note)

        # --- PULSANTE SALVA ---
        self.btn_salva = QPushButton("💾 Salva Modifiche")
        self.btn_salva.setFont(FONT_BUTTON)
        self.btn_salva.setStyleSheet(style.BTN_SALVA_STYLE)
        self.btn_salva.clicked.connect(self.salva)
        form_layout.addWidget(self.btn_salva)

        form_layout.addStretch()

    def _estrai_orari_occupati(self, data_selezionata: str, operatore: str) -> set:
        orari_occupati = set()
        app_id_corrente = self.dati.get("id")
        
        fn_get = getattr(db, "get_appuntamenti", getattr(db, "get_all_appuntamenti", None))
        if not fn_get:
            return orari_occupati

        try:
            appuntamenti = fn_get()
            for app in appuntamenti:
                if isinstance(app, dict):
                    app_id = app.get("id")
                    if app_id == app_id_corrente:
                        continue
                    app_data = str(app.get("data_appuntamento", "")).strip()
                    app_op = str(app.get("operatore", "")).strip()
                    app_ora = app.get("ora_appuntamento", "")
                    durata = int(app.get("durata_minuti", 15))
                else:
                    app_id = app[0] if len(app) > 0 else None
                    if app_id == app_id_corrente:
                        continue
                    app_data = str(app[3]).strip() if len(app) > 3 else ""
                    app_ora = app[4] if len(app) > 4 else ""
                    app_op = str(app[6]).strip() if len(app) > 6 else ""
                    durata = 15

                if isinstance(app_data, (datetime, QDate)):
                    app_data = app_data.strftime("%Y-%m-%d")
                elif "/" in str(app_data):
                    try:
                        app_data = datetime.strptime(str(app_data), "%d/%m/%Y").strftime("%Y-%m-%d")
                    except ValueError:
                        pass

                if isinstance(app_ora, timedelta):
                    tot_sec = int(app_ora.total_seconds())
                    ore = tot_sec // 3600
                    minuti = (tot_sec % 3600) // 60
                    ora_str = f"{ore:02d}:{minuti:02d}"
                else:
                    parti = str(app_ora).split(":")
                    if len(parti) >= 2:
                        ora_str = f"{parti[0].zfill(2)}:{parti[1].zfill(2)}"
                    else:
                        continue

                if not app_op:
                    app_op = "Mario"

                if str(app_data) == str(data_selezionata) and app_op.lower() == operatore.lower():
                    num_slots = max(1, durata // 15)
                    try:
                        t_start = datetime.strptime(ora_str, "%H:%M")
                        for s in range(num_slots):
                            t_slot = (t_start + timedelta(minutes=15 * s)).strftime("%H:%M")
                            orari_occupati.add(t_slot)
                    except ValueError:
                        orari_occupati.add(ora_str)
        except Exception as e:
            print(f"Errore lettura appuntamenti occupati dal DB: {e}")

        return orari_occupati

    def aggiorna_orari_disponibili(self):
        self.combo_ora.clear()

        btn_op = self.group_operatori.checkedButton()
        operatore = btn_op.text() if btn_op else "Mario"
        data_selezionata = self.input_data.date().toString("yyyy-MM-dd")

        fmt = "%H:%M"
        t_curr = datetime.strptime("08:00", fmt)
        t_end = datetime.strptime("20:00", fmt)
        tutti_slot = []
        while t_curr < t_end:
            tutti_slot.append(t_curr.strftime(fmt))
            t_curr += timedelta(minutes=15)

        orari_occupati = self._estrai_orari_occupati(data_selezionata, operatore)

        ora_raw = str(self.dati.get("ora_appuntamento", ""))
        orario_originale = ""
        if ":" in ora_raw:
            parti = ora_raw.split(":")
            orario_originale = f"{int(parti[0]):02d}:{int(parti[1]):02d}"

        data_originale_str = str(self.dati.get("data_appuntamento", ""))
        operatore_originale = str(self.dati.get("operatore", "Mario"))

        slot_disponibili_trovati = False
        for slot in tutti_slot:
            is_orario_corrente = (data_selezionata == data_originale_str and 
                                 operatore.lower() == operatore_originale.lower() and 
                                 slot == orario_originale)
            
            if slot not in orari_occupati or is_orario_corrente:
                self.combo_ora.addItem(slot)
                slot_disponibili_trovati = True

        if not slot_disponibili_trovati:
            self.combo_ora.addItem("Nessun orario disponibile")
            self.combo_ora.setEnabled(False)
        else:
            self.combo_ora.setEnabled(True)
            if orario_originale and data_selezionata == data_originale_str and operatore.lower() == operatore_originale.lower():
                idx = self.combo_ora.findText(orario_originale)
                if idx != -1:
                    self.combo_ora.setCurrentIndex(idx)

    def aggiorna_autocompletamento(self):
        try:
            # Controllo flessibile nel caso la funzione nel db si chiami get_tutti_clienti o get_tutti_pazienti
            fn_clienti = getattr(db, "get_tutti_clienti", getattr(db, "get_tutti_pazienti", None))
            if fn_clienti:
                clienti = fn_clienti()
                self.completer.setModel(QStringListModel(clienti, self))
        except Exception as e:
            print(f"Errore caricamento lista clienti: {e}")

    def _on_cliente_selezionato(self, nome_cliente: str):
        self._cerca_e_imposta_telefono(nome_cliente)

    def _auto_compila_telefono(self):
        nome_cliente = self.input_cliente.text().strip()
        if nome_cliente:
            self._cerca_e_imposta_telefono(nome_cliente)

    def _cerca_e_imposta_telefono(self, nome_cliente: str):
        try:
            fn_tel = getattr(db, "get_telefono_by_cliente", getattr(db, "get_telefono_by_paziente", None))
            if fn_tel:
                telefono = fn_tel(nome_cliente)
                if telefono:
                    self.input_telefono.setText(str(telefono))
        except Exception as e:
            print(f"Errore recupero telefono: {e}")

    def _integra_menu_anno(self, calendar: QCalendarWidget, anno_corrente: int):
        spin_box = calendar.findChild(QSpinBox)
        if spin_box:
            spin_box.hide()

        btn_anno = None
        for btn in calendar.findChildren(QToolButton):
            txt = btn.text().strip()
            if txt.isdigit() and len(txt) == 4:
                btn_anno = btn
                break

        if not btn_anno:
            return

        menu_anno = QMenu(btn_anno)
        menu_anno.setProperty("class", "AnnoMenu")

        list_widget = QListWidget(menu_anno)
        list_widget.setFixedWidth(100)
        list_widget.setFixedHeight(220)

        for anno in range(1990, anno_corrente + 10):
            list_widget.addItem(str(anno))

        anno_sel = calendar.selectedDate().year()
        items = list_widget.findItems(str(anno_sel), Qt.MatchExactly)
        if items:
            list_widget.setCurrentItem(items[0])
            list_widget.scrollToItem(items[0])

        action = QWidgetAction(menu_anno)
        action.setDefaultWidget(list_widget)
        menu_anno.addAction(action)

        def on_item_clicked(item):
            anno = int(item.text())
            data = calendar.selectedDate()
            giorno = min(data.day(), QDate(anno, data.month(), 1).daysInMonth())
            calendar.setSelectedDate(QDate(anno, data.month(), giorno))
            menu_anno.close()

        list_widget.itemClicked.connect(on_item_clicked)
        btn_anno.setMenu(menu_anno)
        btn_anno.setPopupMode(QToolButton.InstantPopup)

    def salva(self):
        btn_op = self.group_operatori.checkedButton()
        operatore = btn_op.text() if btn_op else "Mario"
        cliente = self.input_cliente.text().strip()
        telefono = self.input_telefono.text().strip()
        data = self.input_data.date().toString("yyyy-MM-dd")

        if not self.combo_ora.isEnabled() or not self.combo_ora.currentText() or "Nessun orario" in self.combo_ora.currentText():
            QMessageBox.warning(
                self,
                "Attenzione",
                "Non ci sono orari disponibili per la data selezionata!",
            )
            return

        ora_selezionata = self.combo_ora.currentText().strip()
        time_obj = QTime.fromString(ora_selezionata, "HH:mm")
        if not time_obj.isValid():
            QMessageBox.warning(self, "Attenzione", "Ora non valida.")
            return

        orari_occupati = self._estrai_orari_occupati(data, operatore)
        if ora_selezionata in orari_occupati:
            QMessageBox.critical(
                self, 
                "Orario Occupato", 
                f"⚠️ Impossibile salvare!\n\nL'orario {ora_selezionata} per l'operatore '{operatore}' risulta GIÀ OCCUPATO in data {data}."
            )
            self.aggiorna_orari_disponibili()
            return

        ora_db = time_obj.toString("HH:mm:ss")
        note = self.input_note.toPlainText().strip()

        if not cliente or not telefono:
            QMessageBox.warning(
                self,
                "Attenzione",
                "Compila sia il campo Cliente che il Telefono!",
            )
            return

        try:
            import inspect
            sig = inspect.signature(db.update_appuntamento)
            
            # Se la funzione accetta 'totale', passiamolo a 0.0 o evitiamolo. Nel dubbio gestiamo la firma:
            if "totale" in sig.parameters:
                db.update_appuntamento(
                    self.dati["id"], cliente, telefono, data, ora_db, note, operatore=operatore, totale=0.0
                )
            else:
                db.update_appuntamento(
                    self.dati["id"], cliente, telefono, data, ora_db, note, operatore=operatore
                )

            QMessageBox.information(
                self, "Successo", "Appuntamento modificato correttamente!"
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore Salvataggio",
                f"Errore durante l'aggiornamento nel database:\n{e}",
            )