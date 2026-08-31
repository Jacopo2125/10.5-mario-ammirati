# nuovo_appuntamento.py
from datetime import datetime, timedelta
import db
import style
from style import FONT_FORM, FONT_INPUT, FONT_BUTTON
from PySide6.QtCore import (
    QDate,
    QSize,
    QStringListModel,
    QTime,
    Qt,
    Signal,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCalendarWidget,
    QComboBox,
    QCompleter,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidgetAction,
)


class NuovoAppuntamentoWidget(QFrame):

    appuntamento_salvato = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.init_ui()
        self.aggiorna_tutto()

    def init_ui(self):
        form_layout = QVBoxLayout()
        self.setLayout(form_layout)

        # --- TITOLO ---
        title_label = QLabel("Nuovo Appuntamento")
        title_label.setFont(style.FONT_TITLE)
        form_layout.addWidget(title_label)

        # --- NOME CLIENTE ---
        lbl_paziente = QLabel("Nome e Cognome Cliente:")
        lbl_paziente.setFont(FONT_FORM)
        form_layout.addWidget(lbl_paziente)

        self.input_paziente = QLineEdit()
        self.input_paziente.setFont(FONT_INPUT)
        self.input_paziente.setPlaceholderText("es. Mario Rossi")
        self.input_paziente.textChanged.connect(self._auto_compila_telefono_live)

        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.input_paziente.setCompleter(self.completer)

        self.completer.activated.connect(self._on_paziente_selezionato)
        
        popup_view = self.completer.popup()
        if popup_view:
            popup_view.clicked.connect(self._on_popup_cliccato)
            if hasattr(style, "FONT_TENDINA"):  
                popup_view.setFont(style.FONT_TENDINA)
            else:
                popup_view.setFont(style.FONT_INPUT)

        self.input_paziente.editingFinished.connect(self._auto_compila_telefono)
        form_layout.addWidget(self.input_paziente)

        # --- TELEFONO ---
        lbl_telefono = QLabel("Telefono:")
        lbl_telefono.setFont(FONT_FORM)
        form_layout.addWidget(lbl_telefono)

        self.input_telefono = QLineEdit()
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

        oggi = QDate.currentDate()
        self.input_data.setDate(oggi)

        calendar = self.input_data.calendarWidget()
        calendar.setMinimumSize(QSize(500, 400))
        calendar.setFont(FONT_INPUT)
        calendar.setStyleSheet(style.CALENDAR_POPUP_STYLE)
        calendar.setDateRange(QDate(1990, 1, 1), QDate(2499, 12, 31))

        self._integra_menu_anno(calendar, oggi.year())
        form_layout.addWidget(self.input_data)

        self.input_data.dateChanged.connect(self.aggiorna_orari_disponibili)
        calendar.selectionChanged.connect(self.aggiorna_orari_disponibili)
        calendar.clicked.connect(self.aggiorna_orari_disponibili)
        calendar.currentPageChanged.connect(
            lambda y, m: self.aggiorna_orari_disponibili()
        )

        # --- ORA (TENDINA ORARI DISPONIBILI) ---
        lbl_ora = QLabel("Ora Appuntamento:")
        lbl_ora.setFont(FONT_FORM)
        form_layout.addWidget(lbl_ora)

        self.combo_ora = QComboBox()
        self.combo_ora.setFont(FONT_INPUT)
        self.combo_ora.setEditable(False)
        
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
        
        self.combo_ora.currentIndexChanged.connect(self._orario_selezionato)
        form_layout.addWidget(self.combo_ora)
        
        # --- OPERATORE ---
        lbl_operatore = QLabel("Operatore / Parrucchiere:")
        lbl_operatore.setFont(FONT_FORM)
        form_layout.addWidget(lbl_operatore)
        
        layout_operatori = QHBoxLayout()
        self.rb_mario = QRadioButton("Mario")
        self.rb_mario.setFont(FONT_INPUT)
        self.rb_mario.setChecked(True)
        
        self.rb_daniela = QRadioButton("Daniela")
        self.rb_daniela.setFont(FONT_INPUT)
        
        self.group_operatori = QButtonGroup(self)
        self.group_operatori.addButton(self.rb_mario)
        self.group_operatori.addButton(self.rb_daniela)
        
        self.group_operatori.buttonClicked.connect(self.aggiorna_orari_disponibili)
        
        layout_operatori.addWidget(self.rb_mario)
        layout_operatori.addWidget(self.rb_daniela)
        layout_operatori.addStretch()
        form_layout.addLayout(layout_operatori)

        # --- NOTE ---
        lbl_note = QLabel("Note / Trattamenti:")
        lbl_note.setFont(FONT_FORM)
        form_layout.addWidget(lbl_note)

        self.input_note = QTextEdit()
        self.input_note.setFont(FONT_INPUT)
        self.input_note.setMaximumHeight(90)
        self.input_note.setPlaceholderText("es. Taglio, piega, colore...")
        form_layout.addWidget(self.input_note)

        # --- SALVA ---
        btn_salva = QPushButton("➕ Salva Appuntamento")
        btn_salva.setFont(FONT_BUTTON)
        btn_salva.setStyleSheet(style.BTN_SALVA_STYLE)
        btn_salva.clicked.connect(self.salva_appuntamento)
        form_layout.addWidget(btn_salva)

        form_layout.addStretch()

    def _orario_selezionato(self, index):
        """Aggiornato per recepire qualsiasi cambio di indice, sia interno che esterno"""
        if index >= 0:
            orario_scelto = self.combo_ora.itemText(index)
            if orario_scelto and "Nessun orario" not in orario_scelto:
                if self.combo_ora.currentIndex() != index:
                    self.combo_ora.setCurrentIndex(index)

    def aggiorna_tutto(self):
        self.aggiorna_autocompletamento()
        self.aggiorna_orari_disponibili()
    
    def imposta_data_esterna(self, qdate_obj: QDate):
        if qdate_obj.isValid():
            self.input_data.setDate(qdate_obj)
            self.aggiorna_orari_disponibili()

    def imposta_operatore_esterno(self, nome_operatore: str):
        op_lower = nome_operatore.strip().lower()
        self.group_operatori.blockSignals(True)
        if "mario" in op_lower:
            self.rb_mario.setChecked(True)
        elif "daniela" in op_lower:
            self.rb_daniela.setChecked(True)
        self.group_operatori.blockSignals(False)
        self.aggiorna_orari_disponibili()
        
    def imposta_orario_esterno(self, ora_str: str):
        index = self.combo_ora.findText(ora_str)
        if index != -1:
            self.combo_ora.setCurrentIndex(index)
        else:
            self.combo_ora.addItem(ora_str)
            self.combo_ora.setCurrentText(ora_str)

    def imposta_dati_esterni(self, nome: str, telefono: str):
        if nome:
            self.input_paziente.setText(nome)
        if telefono:
            self.input_telefono.setText(telefono)

    def aggiorna_autocompletamento(self):
        try:
            if hasattr(db, "get_tutti_pazienti"):
                pazienti = db.get_tutti_pazienti()
                self.completer.setModel(QStringListModel(pazienti, self))
                
                popup = self.completer.popup()
                if popup:
                    if hasattr(style, "FONT_INPUT"):
                        popup.setFont(style.FONT_INPUT)
        except Exception as e:
            print(f"Errore caricamento lista clienti: {e}")

    def _on_paziente_selezionato(self, nome_paziente: str):
        if nome_paziente:
            self.input_paziente.setText(nome_paziente)
            self._cerca_e_imposta_dati_cliente(nome_paziente)

    def _on_popup_cliccato(self, index):
        nome_paziente = index.data(Qt.DisplayRole)
        if nome_paziente:
            self.input_paziente.setText(nome_paziente)
            self._cerca_e_imposta_dati_cliente(nome_paziente)

    def _auto_compila_telefono(self):
        nome_paziente = self.input_paziente.text().strip()
        if nome_paziente:
            self._cerca_e_imposta_dati_cliente(nome_paziente)
            
    def _auto_compila_telefono_live(self, testo: str):
        testo_pulito = testo.strip()
        if len(testo_pulito) > 2:  
            try:
                if hasattr(db, "get_telefono_by_cliente"):
                    telefono = db.get_telefono_by_cliente(testo_pulito)
                    if telefono:
                        self.input_telefono.setText(str(telefono))
            except Exception:
                pass

    def _cerca_e_imposta_dati_cliente(self, nome_cliente: str):
        try:
            if hasattr(db, "get_telefono_by_cliente"):
                telefono = db.get_telefono_by_cliente(nome_cliente)
                if telefono:
                    self.input_telefono.setText(str(telefono))

            if hasattr(db, "get_ultimo_operatore_by_cliente"):
                operatore_frequente = db.get_ultimo_operatore_by_cliente(nome_cliente)
                if operatore_frequente:
                    op_str = operatore_frequente.strip().lower()
                    
                    self.group_operatori.blockSignals(True)
                    if op_str == "mario":
                        self.rb_mario.setChecked(True)
                    elif op_str == "daniela":
                        self.rb_daniela.setChecked(True)
                    self.group_operatori.blockSignals(False)
                    
                    self.aggiorna_orari_disponibili()

        except Exception as e:
            print(f"Errore recupero dati cliente dal DB: {e}")

    def _estrai_orari_occupati(self, data_selezionata: str, operatore: str) -> set:
        orari_occupati = set()
        fn_get = getattr(db, "get_appuntamenti", getattr(db, "get_all_appuntamenti", None))
        if not fn_get:
            return orari_occupati

        try:
            appuntamenti = fn_get()
            for app in appuntamenti:
                if isinstance(app, dict):
                    app_data = str(app.get("data_appuntamento", "")).strip()
                    app_op = str(app.get("operatore", "")).strip()
                    app_ora = app.get("ora_appuntamento", "")
                    durata = int(app.get("durata_minuti", 15))
                else:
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
                    try:
                        t_start = datetime.strptime(ora_str, "%H:%M")
                        for s in range(max(1, durata // 15)):
                            t_slot = (t_start + timedelta(minutes=15 * s)).strftime("%H:%M")
                            orari_occupati.add(t_slot)
                    except ValueError:
                        orari_occupati.add(ora_str)

        except Exception as e:
            print(f"Errore lettura appuntamenti occupati dal DB: {e}")

        return orari_occupati

    def aggiorna_orari_disponibili(self, ora_da_mantenere=None):
        # Se l'argomento passato non è una stringa (es. arriva un QDate o QDateTime dai segnali), lo ignoriamo
        if not isinstance(ora_da_mantenere, str):
            ora_da_mantenere = None

        if ora_da_mantenere is None and self.combo_ora.isEnabled():
            ora_da_mantenere = self.combo_ora.currentText()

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

        slot_disponibili_trovati = False
        for slot in tutti_slot:
            if slot not in orari_occupati:
                self.combo_ora.addItem(slot)
                slot_disponibili_trovati = True

        if not slot_disponibili_trovati:
            self.combo_ora.addItem("Nessun orario disponibile")
            self.combo_ora.setEnabled(False)
        else:
            self.combo_ora.setEnabled(True)
            if ora_da_mantenere and "Nessun orario" not in ora_da_mantenere:
                index = self.combo_ora.findText(ora_da_mantenere)
                if index != -1:
                    self.combo_ora.setCurrentIndex(index)

    def _integra_menu_anno(self, calendar: QCalendarWidget, anno_limite: int):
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

        for anno in range(1990, anno_limite + 1):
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
            
            new_date = QDate(anno, data.month(), giorno)
            calendar.setSelectedDate(new_date)
            calendar.setCurrentPage(anno, data.month())
            menu_anno.close()

        list_widget.itemClicked.connect(on_item_clicked)

        btn_anno.setMenu(menu_anno)
        btn_anno.setPopupMode(QToolButton.InstantPopup)

    def salva_appuntamento(self):
        btn_op = self.group_operatori.checkedButton()
        operatore = btn_op.text() if btn_op else "Mario"
        paziente = self.input_paziente.text().strip()
        telefono = self.input_telefono.text().strip()
        data = self.input_data.date().toString("yyyy-MM-dd")

        ora_testo = self.combo_ora.currentText().strip()

        if not paziente or not telefono:
            QMessageBox.warning(self, "Attenzione", "Compila sia il campo Cliente che il Telefono!")
            return

        if not ora_testo or "Nessun orario" in ora_testo:
            QMessageBox.warning(self, "Attenzione", "Nessun orario disponibile selezionato per questo giorno!")
            return

        time_obj = QTime.fromString(ora_testo, "HH:mm")
        if not time_obj.isValid():
            QMessageBox.warning(self, "Attenzione", "Ora non valida.")
            return

        orari_occupati = self._estrai_orari_occupati(data, operatore)
        if ora_testo in orari_occupati:
            QMessageBox.critical(
                self, 
                "Errore", 
                "Questo orario è già occupato, scegli un'altra ora!"
            )
            self.aggiorna_orari_disponibili()
            return

        ora = time_obj.toString("HH:mm:ss")
        note = self.input_note.toPlainText().strip()

        try:
            db.add_appuntamento(paziente, telefono, data, ora, note, operatore)
            
            QMessageBox.information(
                self, 
                "Successo", 
                f"Appuntamento con {operatore} per le ore {ora_testo} salvato correttamente!"
            )

            self.input_paziente.clear()
            self.input_telefono.clear()
            self.input_note.clear()
            self.rb_mario.setChecked(True)

            self.aggiorna_tutto()
            self.appuntamento_salvato.emit()

        except Exception as e:
            QMessageBox.critical(self, "Errore Salvataggio", f"Errore durante l'inserimento:\n{e}")