from datetime import datetime, timedelta
from core import db
from core import style
from core.style import FONT_FORM, FONT_INPUT, FONT_BUTTON
from PySide6.QtCore import (
    QDate,
    QSize,
    QStringListModel,
    QTime,
    Qt,
    Signal,
)
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QCompleter,
    QDateEdit,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
)


_STILE_TENDINA = """
    QComboBox, QDateEdit {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 8px 12px;
        color: #2E2923;
    }
    QComboBox:focus, QDateEdit:focus {
        border: 2px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QComboBox::drop-down, QDateEdit::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 36px;
        border-left: 1px solid #E4DCCB;
        border-top-right-radius: 10px;
        border-bottom-right-radius: 10px;
    }
"""


class NuovoAppuntamentoWidget(QFrame):
    """Card con il form di creazione appuntamento, aperta dentro una finestra."""

    appuntamento_salvato = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setObjectName("nuovoAppuntamentoCard")
        self.setStyleSheet(style.STYLE_CARD_NUOVO_APPUNTAMENTO)
        self.init_ui()
        self.aggiorna_tutto()

    def init_ui(self):
        form_layout = QVBoxLayout()
        form_layout.setContentsMargins(18, 16, 18, 16)
        form_layout.setSpacing(6)
        self.setLayout(form_layout)

        title_label = QLabel("Nuovo Appuntamento")
        title_label.setFont(QFont("Georgia", 18, QFont.Weight.Bold))
        title_label.setStyleSheet(
            "font-family: Georgia; font-size: 18pt; font-weight: bold;"
            " background: transparent; border: none;"
        )
        form_layout.addWidget(title_label)

        lbl_paziente = QLabel("Nome e Cognome Cliente:")
        lbl_paziente.setFont(FONT_FORM)
        form_layout.addWidget(lbl_paziente)

        self.input_paziente = QLineEdit()
        self.input_paziente.setFont(FONT_INPUT)
        self.input_paziente.setFixedHeight(54)
        self.input_paziente.setPlaceholderText("es. Mario Rossi")
        self.input_paziente.textChanged.connect(self._auto_compila_telefono_live)

        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.input_paziente.setCompleter(self.completer)
        self.completer.activated.connect(self._on_paziente_selezionato)

        popup_view = self.completer.popup()
        from interfaccia.widgets_utili import arrotonda_suggerimenti
        arrotonda_suggerimenti(self.completer)
        if popup_view:
            popup_view.clicked.connect(self._on_popup_cliccato)
            if hasattr(style, "FONT_TENDINA"):
                popup_view.setFont(style.FONT_TENDINA)
            else:
                popup_view.setFont(style.FONT_INPUT)

        self.input_paziente.editingFinished.connect(self._auto_compila_telefono)
        form_layout.addWidget(self.input_paziente)

        lbl_telefono = QLabel("Telefono:")
        lbl_telefono.setFont(FONT_FORM)
        form_layout.addWidget(lbl_telefono)

        self.input_telefono = QLineEdit()
        self.input_telefono.setFont(FONT_INPUT)
        self.input_telefono.setFixedHeight(54)
        self.input_telefono.setPlaceholderText("es. 333 123 4567")
        form_layout.addWidget(self.input_telefono)

        lbl_data = QLabel("Data Appuntamento:")
        lbl_data.setFont(FONT_FORM)
        form_layout.addWidget(lbl_data)

        self.input_data = QDateEdit()
        self.input_data.setFont(FONT_INPUT)
        self.input_data.setFixedHeight(54)
        self.input_data.setDisplayFormat("dd/MM/yyyy")
        self.input_data.setCalendarPopup(True)
        self.input_data.lineEdit().setReadOnly(True)
        self.input_data.setStyleSheet(
            _STILE_TENDINA
            + """
            QDateEdit {
                padding-right: 58px;
            }
            QDateEdit QLineEdit {
                border: none;
                background: transparent;
                padding: 0px 4px;
                min-height: 0px;
            }
            QDateEdit::drop-down {
                subcontrol-origin: margin;
                subcontrol-position: center right;
                width: 52px;
                border: none;
                background: transparent;
            }
            QDateEdit::down-arrow {
                image: url('image/calendario.png');
                width: 34px;
                height: 34px;
            }
            """
        )

        oggi = QDate.currentDate()
        fine_anni = QDate(oggi.year() + 10, 12, 31)
        self.input_data.setDateRange(oggi, fine_anni)
        self.input_data.setDate(oggi)

        calendar = self.input_data.calendarWidget()
        calendar.setMinimumSize(QSize(500, 400))
        calendar.setFont(FONT_INPUT)
        calendar.setStyleSheet(style.CALENDAR_NUOVO_APPUNTAMENTO_STYLE)
        calendar.setDateRange(oggi, fine_anni)

        from interfaccia.widgets_utili import integra_menu_anno, integra_menu_mesi
        integra_menu_anno(calendar, anno_limite=fine_anni.year(), anno_minimo=oggi.year())
        integra_menu_mesi(calendar)
        form_layout.addWidget(self.input_data)

        from interfaccia.widgets_utili import abilita_click_apri_calendario
        abilita_click_apri_calendario(
            self.input_data,
            popup_style=style.CALENDAR_NUOVO_APPUNTAMENTO_STYLE,
            data_minima=oggi,
        )

        self.input_data.dateChanged.connect(self.aggiorna_orari_disponibili)
        calendar.selectionChanged.connect(self.aggiorna_orari_disponibili)
        calendar.clicked.connect(self.aggiorna_orari_disponibili)
        calendar.currentPageChanged.connect(lambda y, m: self.aggiorna_orari_disponibili())

        lbl_ora = QLabel("Ora Appuntamento:")
        lbl_ora.setFont(FONT_FORM)
        form_layout.addWidget(lbl_ora)

        from interfaccia.widgets_utili import ComboOrario
        self.combo_ora = ComboOrario()
        self.combo_ora.setFont(FONT_INPUT)
        self.combo_ora.setFixedHeight(54)
        self.combo_ora.setEditable(False)
        self.combo_ora.setMaxVisibleItems(8)
        self.combo_ora.setStyleSheet(
            _STILE_TENDINA
            + """
            QComboBox {
                padding-right: 58px;
            }
            QComboBox::drop-down {
                subcontrol-origin: margin;
                subcontrol-position: center right;
                width: 52px;
                border: none;
                background: transparent;
            }
            QComboBox::down-arrow {
                image: url('image/orologio.png');
                width: 34px;
                height: 34px;
            }
            """
        )
        self.combo_ora.currentIndexChanged.connect(self._orario_selezionato)
        form_layout.addWidget(self.combo_ora)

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

        lbl_note = QLabel("Note:")
        lbl_note.setFont(FONT_FORM)
        form_layout.addWidget(lbl_note)

        self.input_note = QTextEdit()
        self.input_note.setFont(FONT_INPUT)
        self.input_note.setMaximumHeight(240)
        self.input_note.setMinimumHeight(180)
        self.input_note.setPlaceholderText("es. Taglio, piega, colore...")
        form_layout.addWidget(self.input_note)
        from interfaccia.widgets_utili import abilita_auto_puntini
        abilita_auto_puntini(self.input_note)

        riga_pulsanti = QHBoxLayout()
        riga_pulsanti.setSpacing(8)

        btn_annulla = QPushButton("Annulla")
        btn_annulla.setAutoDefault(False)
        btn_annulla.setDefault(False)
        btn_annulla.setFont(FONT_BUTTON)
        btn_annulla.setCursor(Qt.PointingHandCursor)
        btn_annulla.setStyleSheet(style.STYLE_BTN_ANNULLA)
        btn_annulla.clicked.connect(self._chiudi_finestra)

        btn_salva = QPushButton("➕ Salva Appuntamento")
        btn_salva.setAutoDefault(False)
        btn_salva.setDefault(False)
        btn_salva.setFont(FONT_BUTTON)
        btn_salva.setCursor(Qt.PointingHandCursor)
        btn_salva.setStyleSheet(style.STYLE_BTN_SALVA_NUOVO)
        btn_salva.clicked.connect(self.salva_appuntamento)

        riga_pulsanti.addWidget(btn_salva, 1)
        riga_pulsanti.addWidget(btn_annulla, 1)
        form_layout.addLayout(riga_pulsanti)

    def _chiudi_finestra(self):
        finestra = self.window()
        if isinstance(finestra, QDialog):
            finestra.reject()
        else:
            finestra.close()

    def _orario_selezionato(self, index):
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
            if qdate_obj < QDate.currentDate():
                qdate_obj = QDate.currentDate()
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
        if self._orario_gia_passato(ora_str):
            return
        index = self.combo_ora.findText(ora_str)
        if index != -1:
            self.combo_ora.setCurrentIndex(index)
        else:
            self.combo_ora.addItem(ora_str)
            self.combo_ora.setCurrentText(ora_str)

    def _orario_gia_passato(self, ora_str):
        data = self.input_data.date()
        oggi = QDate.currentDate()
        if data > oggi:
            return False
        if data < oggi:
            return True
        ora = QTime.fromString(str(ora_str).strip()[:5], "HH:mm")
        return ora.isValid() and ora < QTime.currentTime()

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
                if popup and hasattr(style, "FONT_INPUT"):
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

    def _operatore_scelto(self):
        btn_op = self.group_operatori.checkedButton()
        return btn_op.text() if btn_op else "Mario"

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
        self.combo_ora.sospendi_tendina()
        self.combo_ora.blockSignals(True)
        try:
            if not isinstance(ora_da_mantenere, str):
                ora_da_mantenere = None

            if ora_da_mantenere is None and self.combo_ora.isEnabled():
                ora_da_mantenere = self.combo_ora.currentText()

            self.combo_ora.clear()

            operatore = self._operatore_scelto()
            data_selezionata = self.input_data.date().toString("yyyy-MM-dd")

            fmt = "%H:%M"
            t_curr = datetime.strptime("08:00", fmt)
            t_end = datetime.strptime("21:00", fmt)
            tutti_slot = []
            while t_curr <= t_end:
                tutti_slot.append(t_curr.strftime(fmt))
                t_curr += timedelta(minutes=15)

            orari_occupati = self._estrai_orari_occupati(data_selezionata, operatore)
            data_scelta = self.input_data.date()
            e_oggi = data_scelta == QDate.currentDate()
            e_passato = data_scelta < QDate.currentDate()
            adesso = QTime.currentTime()

            slot_disponibili_trovati = False
            for slot in tutti_slot:
                if e_passato:
                    continue
                if e_oggi:
                    ora_slot = QTime.fromString(slot, "HH:mm")
                    if ora_slot.isValid() and ora_slot < adesso:
                        continue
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
        finally:
            self.combo_ora.blockSignals(False)
            self.combo_ora.riprendi_tendina()

    def salva_appuntamento(self):
        operatore = self._operatore_scelto()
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

        if self.input_data.date() < QDate.currentDate():
            QMessageBox.warning(
                self, "Attenzione",
                "Non puoi aggiungere un appuntamento in un giorno precedente a oggi.",
            )
            self.input_data.setDate(QDate.currentDate())
            return

        if self._orario_gia_passato(ora_testo):
            QMessageBox.warning(
                self, "Attenzione",
                "Non puoi aggiungere un appuntamento a un orario già passato.",
            )
            self.aggiorna_orari_disponibili()
            return

        orari_occupati = self._estrai_orari_occupati(data, operatore)
        if ora_testo in orari_occupati:
            QMessageBox.critical(
                self,
                "Errore",
                "Questo orario è già occupato, scegli un'altra ora!",
            )
            self.aggiorna_orari_disponibili()
            return

        num_cifre = "".join(filter(str.isdigit, telefono))
        if len(num_cifre) < 10:
            QMessageBox.warning(self, "Attenzione", "Inserisci un numero di telefono valido!")
            return

        ora = time_obj.toString("HH:mm:ss")
        from interfaccia.widgets_utili import normalizza_nota, testo_campo_nota_semplice
        note = normalizza_nota(testo_campo_nota_semplice(self.input_note))

        try:
            nuovo_id = db.add_appuntamento(
                paziente,
                telefono,
                data,
                ora,
                note,
                operatore,
                messaggio_whatsapp=testo_promemoria_whatsapp(
                    paziente, ora_testo, self.input_data.date(), operatore
                ),
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore Salvataggio",
                "Impossibile salvare l'appuntamento e mettere il messaggio in coda:\n{errore}".format(errore=e),
            )
            return

        if note.strip():
            try:
                db.sincronizza_nota_giorno(paziente, data, note, app_id=nuovo_id)
            except Exception:
                pass

        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None:
            finestra.unisci_appuntamento_locale({
                "id": nuovo_id,
                "cliente": paziente,
                "telefono": telefono,
                "data_appuntamento": str(data)[:10],
                "ora_appuntamento": str(ora)[:5],
                "note": note,
                "operatore": operatore,
            })
        self.appuntamento_salvato.emit()

def testo_promemoria_whatsapp(paziente, ora_testo, data, operatore="Mario", spostato=False, annullato=False, promemoria=False):
    """Testo del messaggio: saluto in base all'ora attuale, data e ora dell'appuntamento."""
    ora_breve = (ora_testo or "")[:5]
    saluto = "Buonasera" if datetime.now().hour >= 13 else "Buongiorno"
    nome_operatore = (operatore or "Mario").strip()

    mesi = (
        "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
        "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre",
    )
    data_formattata = f"{data.day()} {mesi[data.month() - 1]} {data.year()}"
    if annullato:
        frase = f"Il tuo appuntamento con {nome_operatore} del:"
        chiusura_frase = "è stato annullato correttamente."
        saluto_salone = ""
    elif spostato:
        frase = f"Il Suo appuntamento con {nome_operatore} è stato spostato correttamente:"
        chiusura_frase = ""
        saluto_salone = "La aspettiamo nel nostro salone.\n"
    elif promemoria:
        frase = f"Le ricordiamo il Suo appuntamento con {nome_operatore}:"
        chiusura_frase = ""
        saluto_salone = "La aspettiamo nel nostro salone 10.5.\n"
    else:
        frase = f"Le confermiamo il Suo appuntamento con {nome_operatore}:"
        chiusura_frase = ""
        saluto_salone = "La aspettiamo nel nostro salone 10.5.\n"
    righe = [
        "✂️ 10.5 Mario Ammirati",
        "",
        f"{saluto} {paziente},",
        frase,
        "",
        f"📅 Data: *{data_formattata}*",
        "",
        f"🕐 Ora: *{ora_breve}*",
    ]
    if chiusura_frase:
        righe.append("")
        righe.append(chiusura_frase)
    righe.append("")
    if saluto_salone:
        righe.append(saluto_salone.rstrip("\n"))
    righe.append("Per qualsiasi esigenza/info può contattarci al numero +39 3805858496.")
    righe.append("")
    righe.append("Cordiali saluti da 10.5 Mario Ammirati")
    return "\n".join(righe)

