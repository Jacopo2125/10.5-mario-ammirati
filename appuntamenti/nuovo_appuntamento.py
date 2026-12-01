# nuovo_appuntamento.py
"""Scheda "Nuovo Appuntamento": il form con cui si registra una prenotazione.

Stessa finestra e stesso stile di Studio Planamente (card bianca, crema, oro).
Qui resta la scelta dell'operatore, perché l'agenda è divisa tra Mario e Daniela.
"""
from datetime import datetime, timedelta
import ctypes
from ctypes import wintypes
import os
import sys
import threading
import time
import unicodedata
from core import db
from core import style
from core.style import FONT_FORM, FONT_INPUT, FONT_BUTTON
from PySide6.QtCore import (
    QDate,
    QSize,
    QStringListModel,
    QTime,
    QUrl,
    Qt,
    Signal,
)
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QApplication,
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


_ultimo_motivo_invio = ""
_SENTINELLA_APPUNTI = "__10.5_messaggio_in_invio__"
_lotto_whatsapp = 0
_lock_lotto_whatsapp = threading.RLock()
_sessione_web = None
_whatsapp_pronto = False
_invio_verificato = False
_y_casella_whatsapp = None
_blocco_nascondi = False
_invii_whatsapp_aperti = 0
_mutex_invio_whatsapp = None
_lock_invio_whatsapp = None
_bozza_gia_scritta = None
_casella_pronta = None
_casella_svuotata = False
_stato_casella = "sconosciuta"
_fondo_cache = None
_fondo_cache_mac = None


def _percorso_blocco_invio():
    base = os.path.expanduser("~/Library/Application Support/10.5 Mario Ammirati")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "invio_whatsapp.lock")


def _occupa_invio_whatsapp():
    """Segna che un invio è in corso, anche per l'altro programma aperto."""
    global _invii_whatsapp_aperti, _mutex_invio_whatsapp, _lock_invio_whatsapp
    _invii_whatsapp_aperti += 1
    if _invii_whatsapp_aperti > 1:
        return
    if os.name == "nt":
        if _mutex_invio_whatsapp:
            return
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.GetLastError.restype = ctypes.c_uint32
        kernel32.SetLastError.argtypes = [ctypes.c_uint32]
        kernel32.SetLastError(0)
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.WaitForSingleObject.restype = ctypes.c_uint32
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool
        handle = kernel32.CreateMutexW(None, True, "Local\\InvioWhatsApp105")
        if not handle:
            _invii_whatsapp_aperti = max(0, _invii_whatsapp_aperti - 1)
            raise OSError("Impossibile creare il blocco condiviso per WhatsApp.")
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS: l'altra istanza lo possiede.
            # Due minuti, poi si lascia la coda libera. L'attesa infinita la bloccava.
            risultato = kernel32.WaitForSingleObject(handle, 120000)
            if risultato == 0x102:  # WAIT_TIMEOUT
                kernel32.CloseHandle(handle)
                _invii_whatsapp_aperti = max(0, _invii_whatsapp_aperti - 1)
                raise TimeoutError("Un altro invio WhatsApp è ancora in corso.")
            if risultato not in (0, 0x80):  # WAIT_OBJECT_0 / WAIT_ABANDONED
                kernel32.CloseHandle(handle)
                _invii_whatsapp_aperti = max(0, _invii_whatsapp_aperti - 1)
                raise OSError("Impossibile acquisire il blocco condiviso per WhatsApp.")
        _mutex_invio_whatsapp = handle
        return
    if sys.platform != "darwin" or _lock_invio_whatsapp:
        return
    import fcntl

    handle = open(_percorso_blocco_invio(), "a+")
    scadenza = time.monotonic() + 120
    while True:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.monotonic() >= scadenza:
                handle.close()
                _invii_whatsapp_aperti = max(0, _invii_whatsapp_aperti - 1)
                raise TimeoutError("Un altro invio WhatsApp è ancora in corso.")
            time.sleep(0.2)
    _lock_invio_whatsapp = handle


def _libera_invio_whatsapp():
    global _invii_whatsapp_aperti, _mutex_invio_whatsapp, _lock_invio_whatsapp
    if _invii_whatsapp_aperti > 0:
        _invii_whatsapp_aperti -= 1
    if _invii_whatsapp_aperti > 0:
        return
    if os.name == "nt":
        if not _mutex_invio_whatsapp:
            return
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
        kernel32.ReleaseMutex.restype = ctypes.c_bool
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool
        kernel32.ReleaseMutex(_mutex_invio_whatsapp)
        kernel32.CloseHandle(_mutex_invio_whatsapp)
        _mutex_invio_whatsapp = None
        return
    if _lock_invio_whatsapp is None:
        return
    import fcntl

    try:
        fcntl.flock(_lock_invio_whatsapp.fileno(), fcntl.LOCK_UN)
        _lock_invio_whatsapp.close()
    except OSError:
        pass
    _lock_invio_whatsapp = None


def _invio_whatsapp_in_corso():
    """Vero mentre un messaggio sta uscendo e WhatsApp deve restare nascosto."""
    if _invii_whatsapp_aperti > 0 or _nascondi_whatsapp or _blocco_nascondi:
        return True
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenMutexW.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.OpenMutexW.restype = ctypes.c_void_p
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel32.WaitForSingleObject.restype = ctypes.c_uint
        kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel32.OpenMutexW(0x00100000, False, "Local\\InvioWhatsApp105")
        if not handle:
            return False
        attesa = kernel32.WaitForSingleObject(handle, 0)
        if attesa in (0, 128):
            kernel32.ReleaseMutex(handle)
            kernel32.CloseHandle(handle)
            return False
        kernel32.CloseHandle(handle)
        return True
    if sys.platform != "darwin":
        return False
    import fcntl

    percorso = _percorso_blocco_invio()
    if not os.path.isfile(percorso):
        return False
    try:
        with open(percorso, "a+") as handle:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        return False
    return False


def apri_lotto_whatsapp():
    """Più messaggi di fila: WhatsApp resta aperto fino all'ultimo."""
    global _lotto_whatsapp
    _lock_lotto_whatsapp.acquire()
    try:
        _lotto_whatsapp += 1
        _occupa_invio_whatsapp()
    except Exception:
        _lotto_whatsapp = max(0, _lotto_whatsapp - 1)
        _lock_lotto_whatsapp.release()
        raise


def chiudi_lotto_whatsapp():
    """Chiude WhatsApp dopo l'ultimo invio del lotto."""
    global _lotto_whatsapp, _whatsapp_davanti_mac
    try:
        if _lotto_whatsapp > 0:
            _lotto_whatsapp -= 1
            try:
                if _lotto_whatsapp == 0:
                    _whatsapp_davanti_mac = False
                    _termina_sessione_whatsapp_desktop()
            finally:
                _libera_invio_whatsapp()
    finally:
        _lock_lotto_whatsapp.release()


def invia_promemoria_whatsapp(telefono, testo, progresso=None):
    """Preferisce WhatsApp Desktop e usa Web se Desktop non è installato."""
    global _ultimo_motivo_invio
    _ultimo_motivo_invio = ""
    numero = _numero_whatsapp(telefono)
    if not numero:
        return False
    try:
        if _whatsapp_desktop_disponibile():
            return _invia_con_whatsapp_desktop(numero, testo, progresso)
        if os.name == "nt":
            apri_lotto_whatsapp()
            try:
                return _invia_con_whatsapp_web(numero, testo, progresso)
            finally:
                chiudi_lotto_whatsapp()
        return _invia_con_whatsapp_web(numero, testo, progresso)
    except Exception:
        if sys.platform == "darwin" and _mac_manca_permesso_controllo():
            _ultimo_motivo_invio = "permesso"
        return False


def _padre_visibile(widget):
    """La finestra su cui mostrare un avviso, anche se il modulo è già chiuso."""
    if widget is not None and widget.isVisible():
        return widget
    from interfaccia.widgets_utili import finestra_principale

    finestra = finestra_principale(widget)
    if finestra is not None and finestra.isVisible():
        return finestra
    return None


def _nascondi_modulo_prima_di_whatsapp(widget):
    """Chiude il modulo. La barra di caricamento compare dopo, sulla tabella."""
    if widget is None:
        return
    finestra = widget.window()
    if finestra is None or not finestra.isVisible():
        return
    finestra.hide()
    QApplication.processEvents()


def _riapri_modulo_se_serve(widget):
    """L'invio non è finito: il modulo torna davanti, su Windows e sul Mac."""
    if widget is None:
        return
    finestra = widget.window()
    if finestra is None:
        return
    finestra.show()
    finestra.raise_()
    finestra.activateWindow()


def chiedi_riprova(parent, motivo=""):
    """Mostra subito Riprova. True se l'utente vuole ritentare l'invio."""
    if parent is not None and not parent.isVisible():
        parent = _padre_visibile(parent)
    from core import style as _stile_avviso

    box = _stile_avviso.nuovo_messaggio(parent)
    box.setWindowTitle("Errore")
    box.setIcon(QMessageBox.Critical)
    if motivo == "permesso":
        messaggio = (
            "Messaggio non completato!\n"
            "In Privacy e sicurezza apri Accessibilità e attiva Python:\n"
            "è il programma 10.5 Mario Ammirati.\n"
            "Poi premi Riprova."
        )
    elif motivo == "browser":
        messaggio = (
            "Messaggio non completato!\n"
            "Installa WhatsApp oppure Safari, Edge o Chrome e premi Riprova."
        )
    else:
        messaggio = "Messaggio non completato!\nRiprova"
    box.setText(messaggio)
    btn_riprova = box.addButton("Riprova", QMessageBox.AcceptRole)
    box.addButton("Chiudi", QMessageBox.RejectRole)
    box.setDefaultButton(btn_riprova)
    box.setWindowModality(Qt.ApplicationModal)
    box.exec()
    return box.clickedButton() is btn_riprova


def invia_finche_riprova(parent, telefono, testo, barra, indice=0, totale=1):
    """Tenta l'invio. La barra avanza per il tempo reale di questo messaggio."""
    from interfaccia.barra_caricamento import BarraCaricamento

    totale = max(1, int(totale))
    indice = max(0, min(int(indice), totale - 1))

    def progresso(frazione):
        if barra is None or getattr(barra, "_bloccata", False):
            return
        frazione = max(0.0, min(1.0, float(frazione)))
        barra.imposta((indice + frazione) / totale)

    progresso.barra = barra
    if barra is not None and hasattr(barra, "prepara_messaggio"):
        barra.prepara_messaggio(indice, totale)

    while True:
        progresso(0.0)
        if invia_promemoria_whatsapp(telefono, testo, progresso):
            progresso(1.0)
            return True, barra
        if barra is not None:
            barra.blocca()
            barra.close()
        QApplication.processEvents()
        if not chiedi_riprova(parent, _ultimo_motivo_invio):
            return False, barra
        barra = BarraCaricamento(
            _padre_visibile(parent) or parent,
            "Invio In Corso",
            "Invio del messaggio su WhatsApp.",
            manuale=True,
        )
        barra.show()
        QApplication.processEvents()


def _pausa(secondi, progresso=None, da=None, a=None, interrompi=None):
    """Attende il tempo vero dell'invio e, se indicato, fa avanzare la barra.

    Se interrompi segnala un errore, la barra resta dov'è e non viene portata a fine corsa.
    """
    inizio = time.time()
    fine = inizio + secondi
    while time.time() < fine:
        if interrompi is not None and interrompi():
            return False
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(1.0, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        if not _blocco_nascondi:
            QApplication.processEvents()
        if _mostra_accesso:
            pass
        elif _whatsapp_sopra and os.name == "nt" and not _blocco_nascondi:
            _sposta_whatsapp_fuori_schermo(_whatsapp_sopra, fuoco=False)
        elif sys.platform == "darwin" and not _nascondi_whatsapp:
            _tieni_whatsapp_davanti_mac()
        resta = fine - time.time()
        if resta <= 0:
            break
        _attesa_invio(min(0.02, resta))
    if progresso is not None and da is not None and a is not None:
        progresso(a)
    return True


_app_dietro = False
_flag_originali = []
_whatsapp_sopra = None
_whatsapp_davanti_mac = False
_ultimo_davanti_mac = 0.0
_nascondi_whatsapp = False
_thread_nascondi = None
_thread_riapertura = None
_nascosto_fino = 0.0
_finestra_da_ripristinare = None
_app_da_ripristinare_mac = None
_mostra_accesso = False
_posizione_whatsapp_salvata = None
_progresso_attivo = None


def _attesa_invio(secondi, frazione=None):
    """Attende il tempo del messaggio e fa salire la barra di un punto alla volta."""
    progresso = _progresso_attivo
    if progresso is not None and frazione is not None:
        progresso(frazione)
    barra = getattr(progresso, "barra", None) if progresso is not None else None
    if barra is not None and secondi > 0:
        barra.scorri(secondi)
        return
    if secondi > 0:
        time.sleep(secondi)


def _fase_invio(nome):
    """Dice alla barra in che passaggio siamo, così il 98 arriva solo alla fine."""
    barra = getattr(_progresso_attivo, "barra", None) if _progresso_attivo else None
    if barra is not None and hasattr(barra, "inizia_fase"):
        barra.inizia_fase(nome)


def _mentre_scorre(funzione):
    """Fa il lavoro e, nello stesso tempo, la barra non si ferma."""
    import threading

    esito = {}

    def lavoro():
        try:
            esito["valore"] = funzione()
        except Exception as errore:
            esito["errore"] = errore

    filo = threading.Thread(target=lavoro, daemon=True)
    filo.start()
    limite = time.time() + 8
    while filo.is_alive() and time.time() < limite:
        _attesa_invio(0.05)
    filo.join(0.3)
    if "errore" in esito:
        raise esito["errore"]
    return esito.get("valore")


def _attendi_processo(processo, timeout):
    """Aspetta un programma esterno e, intanto, fa scorrere la barra col tempo vero."""
    fine = time.time() + timeout
    while processo.poll() is None and time.time() < fine:
        _attesa_invio(0.05)
    if processo.poll() is None:
        processo.kill()
        try:
            processo.wait(timeout=1)
        except Exception:
            pass
        return False
    return True


def _inizia_app_dietro():
    """WhatsApp va davanti. La finestra del programma resta chiudibile con la X."""
    global _app_dietro, _whatsapp_davanti_mac
    _app_dietro = True
    if sys.platform == "darwin":
        _whatsapp_davanti_mac = True
    _metti_app_dietro()


def _mostra_barre_mac():
    """WhatsApp si è chiuso: la barra torna, così si vede l'attesa che resta."""
    if sys.platform != "darwin":
        return
    from interfaccia.barra_caricamento import BarraCaricamento

    trovata = False
    for finestra in QApplication.topLevelWidgets():
        if isinstance(finestra, BarraCaricamento) and finestra.result() == 0:
            finestra.show()
            finestra.raise_()
            trovata = True
    if trovata:
        QApplication.processEvents()


def _blocco_mostra_whatsapp_mac():
    """Dentro `tell process "WhatsApp"`: finestra visibile, non minimizzata, sullo schermo."""
    return """
set visible to true
set frontmost to true
if (count of windows) > 0 then
    set eraNascosta to false
    try
        if value of attribute "AXMinimized" of window 1 is true then
            set value of attribute "AXMinimized" of window 1 to false
            set eraNascosta to true
        end if
    end try
    set pxMostra to item 1 of (position of window 1)
    set pyMostra to item 2 of (position of window 1)
    set wMostra to item 1 of (size of window 1)
    set hMostra to item 2 of (size of window 1)
    if pxMostra < -3000 or pyMostra < -3000 or wMostra < 400 or hMostra < 300 then
        set position of window 1 to {80, 60}
        set size of window 1 to {1100, 800}
        set eraNascosta to true
    end if
    if eraNascosta then delay 0.15
end if
"""


def _attiva_whatsapp_mac():
    """Porta WhatsApp davanti, con la finestra visibile sullo schermo. True se la finestra c'è."""
    if _mostra_accesso:
        _mostra_whatsapp_sullo_schermo()
        return True
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return "no"
        set px to item 1 of (position of window 1)
        set py to item 2 of (position of window 1)
        if px < -3000 or py < -3000 then return "no"
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=4,
    )
    return uscita == "ok"


def _tieni_whatsapp_davanti_mac(forza=False):
    """WhatsApp resta l'app davanti per tutto l'invio, così la rotellina non si vede."""
    global _ultimo_davanti_mac
    if not _whatsapp_davanti_mac:
        return
    adesso = time.time()
    if not forza and adesso - _ultimo_davanti_mac < 0.4:
        return
    if not forza and _e_whatsapp_mac(_app_davanti_mac()):
        _ultimo_davanti_mac = adesso
        return
    _ultimo_davanti_mac = adesso
    _attiva_whatsapp_mac()


def _porta_app_davanti_mac():
    """A invio finito si torna sul programma, senza aspettare WhatsApp."""
    if sys.platform != "darwin":
        return
    import subprocess

    try:
        subprocess.Popen(
            [
                "osascript",
                "-e",
                'tell application "System Events" to set frontmost of the first process whose unix id is {pid} to true'.format(
                    pid=os.getpid()
                ),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass
    for finestra in QApplication.topLevelWidgets():
        if not finestra.isVisible():
            continue
        if finestra.__class__.__name__ == "BarraCaricamento":
            continue
        finestra.raise_()
        finestra.activateWindow()
    _mostra_barre_mac()


def _metti_app_dietro():
    """Il programma resta aperto, nella stessa posizione. Davanti ci va solo WhatsApp."""
    return


def _ripristina_finestre():
    """L'invio è finito: il programma è rimasto dov'era."""
    global _app_dietro, _flag_originali, _whatsapp_sopra, _whatsapp_davanti_mac
    if _lotto_whatsapp == 0:
        _whatsapp_davanti_mac = False
        _termina_sessione_whatsapp_desktop()
    _app_dietro = False
    _flag_originali = []
    _whatsapp_sopra = None


def _finestre_windows_in_fondo():
    import ctypes
    from ctypes import wintypes

    user32 = _user32()
    if not getattr(_user32, "fondo_pronto", False):
        user32.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        user32.SetWindowPos.restype = wintypes.BOOL
        _user32.fondo_pronto = True
    kernel32 = ctypes.windll.kernel32
    pid_nostro = kernel32.GetCurrentProcessId()
    nostre = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == pid_nostro:
            nostre.append(hwnd)
        return True

    user32.EnumWindows(_user32.tipo_enum(callback), 0)
    for hwnd in nostre:
        user32.SetWindowPos(hwnd, 1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)


def _nostre_finestre_windows():
    """Handle delle finestre visibili di questo programma."""
    from ctypes import wintypes
    import ctypes

    user32 = _user32()
    kernel32 = ctypes.windll.kernel32
    pid_nostro = kernel32.GetCurrentProcessId()
    nostre = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == pid_nostro:
            nostre.append(hwnd)
        return True

    user32.EnumWindows(_user32.tipo_enum(callback), 0)
    return nostre


def _porta_finestre_windows_davanti():
    """Riporta il programma davanti dopo che WhatsApp ha finito."""
    user32 = _user32()
    if not getattr(_user32, "fondo_pronto", False):
        return
    nostre = _nostre_finestre_windows()
    if not nostre:
        return
    for hwnd in nostre:
        user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002)
    user32.SetForegroundWindow(nostre[-1])


def _numero_whatsapp(telefono):
    cifre = "".join(ch for ch in str(telefono) if ch.isdigit())
    if cifre.startswith("00"):
        cifre = cifre[2:]
    if not cifre.startswith("39") and len(cifre) == 10:
        cifre = "39" + cifre
    return cifre


def _normalizza_testo(testo):
    """Confronta i messaggi ignorando spazi, accenti spezzati e caratteri invisibili."""
    pulito = unicodedata.normalize("NFC", str(testo or ""))
    for carattere in ("\u200b", "\u200c", "\u200d", "\ufeff"):
        pulito = pulito.replace(carattere, "")
    pulito = pulito.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    righe = [" ".join(riga.split()) for riga in pulito.split("\n")]
    return "\n".join(righe).strip()


def _stessa_bozza(letto, atteso):
    """Vero solo se negli appunti c'è esattamente il messaggio da inviare."""
    return bool(atteso) and _normalizza_testo(letto) == _normalizza_testo(atteso)


def _appunti_win32():
    """Appunti di Windows senza la finestrella di Qt."""
    import ctypes
    from ctypes import wintypes

    if getattr(_appunti_win32, "pronto", False):
        user32 = _appunti_win32.user32
        kernel32 = _appunti_win32.kernel32
    else:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.CloseClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.GetClipboardData.argtypes = [wintypes.UINT]
        user32.GetClipboardData.restype = wintypes.HANDLE
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalFree.restype = wintypes.HGLOBAL
        _appunti_win32.user32 = user32
        _appunti_win32.kernel32 = kernel32
        _appunti_win32.pronto = True
    return user32, kernel32


def _appunti_win32_leggi():
    """Legge il testo Unicode. Se WhatsApp tiene gli appunti, riprova senza aprire finestre."""
    import ctypes

    user32, kernel32 = _appunti_win32()
    for _ in range(12):
        if not user32.OpenClipboard(None):
            time.sleep(0.04)
            continue
        try:
            handle = user32.GetClipboardData(13)
            if not handle:
                return ""
            puntatore = kernel32.GlobalLock(handle)
            if not puntatore:
                return ""
            try:
                return ctypes.wstring_at(puntatore) or ""
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
    return ""


def _appunti_win32_scrivi(testo):
    """Scrive il testo Unicode. La memoria passa a Windows se la scrittura riesce."""
    import ctypes

    user32, kernel32 = _appunti_win32()
    dati = (testo or "").encode("utf-16-le") + b"\x00\x00"
    for _ in range(12):
        if not user32.OpenClipboard(None):
            time.sleep(0.04)
            continue
        try:
            if not user32.EmptyClipboard():
                continue
            memoria = kernel32.GlobalAlloc(0x0002, len(dati))
            if not memoria:
                return
            puntatore = kernel32.GlobalLock(memoria)
            if not puntatore:
                kernel32.GlobalFree(memoria)
                return
            ctypes.memmove(puntatore, dati, len(dati))
            kernel32.GlobalUnlock(memoria)
            if user32.SetClipboardData(13, memoria):
                return
            kernel32.GlobalFree(memoria)
            return
        finally:
            user32.CloseClipboard()


def _appunti_letti():
    """Legge gli appunti dal sistema: su Windows con user32, sul Mac con pbpaste."""
    if os.name == "nt":
        return _appunti_win32_leggi()
    if sys.platform == "darwin":
        import subprocess
        try:
            risultato = subprocess.run(
                ["pbpaste"], capture_output=True, timeout=4,
            )
            return (risultato.stdout or b"").decode("utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            pass
    app = QApplication.instance()
    if app is None:
        return ""
    try:
        return app.clipboard().text() or ""
    except Exception:
        return ""


def _appunti_scrivi(testo):
    if os.name == "nt":
        _appunti_win32_scrivi(testo)
        return
    if sys.platform == "darwin":
        import subprocess
        try:
            subprocess.run(["pbcopy"], input=(testo or "").encode("utf-8"), timeout=4)
            return
        except (OSError, subprocess.TimeoutExpired):
            pass
    app = QApplication.instance()
    if app is None:
        return
    try:
        app.clipboard().setText(testo or "")
    except Exception:
        return


def _esegui_con_barra(argv, timeout, stdin_testo=None, nascondi_finestra=False):
    """Lancia un comando e, mentre lavora, fa scorrere la barra col tempo vero."""
    import subprocess

    try:
        processo = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE if stdin_testo is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if nascondi_finestra else 0,
        )
    except OSError:
        return None
    if stdin_testo is not None and processo.stdin is not None:
        try:
            processo.stdin.write(stdin_testo)
            processo.stdin.close()
        except Exception:
            processo.kill()
            return None
    if not _attendi_processo(processo, timeout):
        return None
    try:
        uscita, errore = processo.communicate(timeout=2)
    except Exception:
        return None
    return processo.returncode, uscita or "", errore or ""


def _osascript(script, timeout=25):
    """Esegue uno script di macOS. None se il sistema rifiuta il comando."""
    risultato = _esegui_con_barra(["osascript", "-"], timeout, stdin_testo=script)
    if risultato is None:
        _osascript.ultimo_errore = "osascript non disponibile"
        return None
    codice, uscita, errore = risultato
    if codice != 0:
        _osascript.ultimo_errore = errore.strip()
        return None
    _osascript.ultimo_errore = ""
    return uscita.strip()


_osascript.ultimo_errore = ""


def _mac_manca_permesso_controllo():
    errore = (_osascript.ultimo_errore or "").lower()
    return any(
        frase in errore
        for frase in (
            "not authorized",
            "not permitted",
            "assistive",
            "accessib",
            "-25211",
            "-1719",
            "-1743",
            "non è autorizzato",
            "non autorizzato",
        )
    )


def _app_davanti_mac():
    import subprocess

    try:
        asn = subprocess.run(
            ["lsappinfo", "front"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if asn.returncode != 0:
            return ""
        info = subprocess.run(
            ["lsappinfo", "info", "-only", "name,bundleid", asn.stdout.strip()],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    testo = info.stdout or ""
    if "net.whatsapp.WhatsApp" in testo or "WhatsApp" in testo:
        return "WhatsApp"
    if 'name="' not in testo:
        return ""
    return testo.split('name="', 1)[1].split('"', 1)[0]


def _e_whatsapp_mac(nome):
    return (nome or "").startswith("WhatsApp")


def _whatsapp_segnala_numero_errato_mac():
    uscita = _osascript(
        """
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
        set nomi to ""
        repeat with f in windows
            try
                set nomi to nomi & (name of f as text) & linefeed
            end try
            try
                repeat with s in sheets of f
                    try
                        set nomi to nomi & (name of s as text) & linefeed
                    end try
                    try
                        repeat with t in static texts of s
                            set nomi to nomi & (value of t as text) & linefeed
                        end repeat
                    end try
                end repeat
            end try
        end repeat
        return nomi
    end tell
end tell
"""
    )
    if not uscita:
        return False
    titolo = uscita.lower()
    return _testo_numero_non_valido(titolo)


def _attendi_whatsapp_mac(secondi, progresso=None, da=None, a=None):
    """Aspetta che la finestra di WhatsApp sia visibile sullo schermo, non solo il processo."""
    inizio = time.time()
    while time.time() - inizio < secondi:
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(1.0, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        if _attiva_whatsapp_mac():
            if progresso is not None and a is not None:
                progresso(a)
            return True
        if not _pausa(0.25):
            return False
    return False


def _testo_numero_non_valido(titolo):
    """Solo l'avviso del numero sbagliato. La schermata di accesso non è un errore."""
    frasi = (
        "non è valido",
        "non valido",
        "isn't on whatsapp",
        "is not on whatsapp",
        "non è su whatsapp",
        "non risulta",
        "url is invalid",
    )
    return any(frase in (titolo or "") for frase in frasi)


def _leggi_schermata_whatsapp_mac():
    """Testo della finestra di WhatsApp, per capire se c'è l'accesso o la chat."""
    return _osascript(
        """
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
        if (count of windows) is 0 then return ""
        set f to window 1
        set nomi to ""
        try
            set nomi to name of f as text
        end try
        set i to 0
        repeat with t in static texts of f
            set i to i + 1
            if i > 15 then exit repeat
            try
                set nomi to nomi & linefeed & (value of t as text)
            end try
        end repeat
        repeat with s in sheets of f
            try
                set nomi to nomi & linefeed & (name of s as text)
            end try
            set j to 0
            repeat with t in static texts of s
                set j to j + 1
                if j > 8 then exit repeat
                try
                    set nomi to nomi & linefeed & (value of t as text)
                end try
            end repeat
        end repeat
        return nomi
    end tell
end tell
""",
        timeout=4,
    ) or ""


def _testo_e_accesso(testo):
    """Vero se il testo è la pagina per entrare in WhatsApp."""
    testo = (testo or "").lower()
    frasi = (
        "codice qr",
        "inquadra",
        "dispositivi collegati",
        "collega un dispositivo",
        "accedi a whatsapp",
        "passaggi per accedere",
        "linked devices",
        "scan the qr",
        "log into whatsapp",
        "inserisci il numero di telefono",
        "link with phone",
        "collega il telefono",
        "toque em",
        "usa whatsapp sul tuo computer",
    )
    return any(frase in testo for frase in frasi)


def _e_schermata_accesso_mac(testo=None):
    """Vero se WhatsApp è aperto sulla pagina per accedere."""
    if testo is None:
        testo = _leggi_schermata_whatsapp_mac()
    return _testo_e_accesso(testo)


def _nuova_automazione():
    """Apre l'automazione di Windows nel processo, senza avviare PowerShell."""
    import comtypes.client
    from comtypes.gen import UIAutomationClient as uia

    comtypes.client.GetModule("UIAutomationCore.dll")
    auto = comtypes.client.CreateObject(
        "{ff48dba4-60ef-4201-aa87-54103eef594e}",
        interface=uia.IUIAutomation,
    )
    return auto, uia


_automazione_filo = {}


def _automazione_di_questo_filo():
    """Una sola automazione per filo: ricrearla a ogni lettura rendeva lento l'invio."""
    import comtypes

    filo = threading.get_ident()
    coppia = _automazione_filo.get(filo)
    if coppia is not None:
        return coppia
    comtypes.CoInitialize()
    coppia = _nuova_automazione()
    _automazione_filo[filo] = coppia
    return coppia


def _sul_filo_automazione(calcolo):
    """Legge WhatsApp su questo filo. L'automazione resta pronta e non si ricrea a ogni lettura."""
    for _ in range(2):
        try:
            auto, uia = _automazione_di_questo_filo()
            return calcolo(auto, uia)
        except Exception:
            _automazione_filo.pop(threading.get_ident(), None)
    return None


def _area_elemento(el):
    try:
        r = el.CurrentBoundingRectangle
        return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:
        return 0, 0, 0, 0


def _area_finestra_automazione(hwnd, el):
    sinistra, alto, destra, basso = _area_elemento(el)
    if basso > alto and destra > sinistra:
        return sinistra, alto, destra, basso
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return 0, 0, 0, 0
    return rettangolo.left, rettangolo.top, rettangolo.right, rettangolo.bottom


def _valore_elemento(el, uia):
    """Testo del campo, con gli stessi tre modi usati prima."""
    for codice, interfaccia, modo in (
        (uia.UIA_ValuePatternId, uia.IUIAutomationValuePattern, "valore"),
        (uia.UIA_TextPatternId, uia.IUIAutomationTextPattern, "testo"),
        (uia.UIA_LegacyIAccessiblePatternId, uia.IUIAutomationLegacyIAccessiblePattern, "valore"),
    ):
        try:
            grezzo = el.GetCurrentPattern(codice)
            if not grezzo:
                continue
            pattern = grezzo.QueryInterface(interfaccia)
            if modo == "testo":
                testo = pattern.DocumentRange.GetText(4000)
            else:
                testo = pattern.CurrentValue
            return "" if testo is None else str(testo)
        except Exception:
            continue
    return None


def _leggi_schermata_whatsapp_windows():
    """Testo letto da WhatsApp Desktop, per capire se chiede l'accesso."""
    def calcolo(auto, uia):
        cond = auto.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId, uia.UIA_TextControlTypeId,
        )
        parti = []
        for hwnd in _finestre_ui_whatsapp():
            titolo = _titolo_finestra(hwnd)
            if titolo:
                parti.append(titolo)
            try:
                win = auto.ElementFromHandle(int(hwnd))
                lista = win.FindAll(uia.TreeScope_Descendants, cond)
            except Exception:
                continue
            visti = 0
            for indice in range(int(lista.Length)):
                visti += 1
                if visti > 40:
                    break
                try:
                    nome = lista.GetElement(indice).CurrentName
                except Exception:
                    nome = ""
                if nome:
                    parti.append(str(nome))
        return "\n".join(parti)

    return (_sul_filo_automazione(calcolo) or "").strip()


def _leggi_whatsapp_una_volta():
    """Una sola lettura: la casella in basso e i testi per l'accesso."""
    def calcolo(auto, uia):
        campi = auto.CreateOrCondition(
            auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_EditControlTypeId),
            auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_DocumentControlTypeId),
        )
        cond = auto.CreateOrCondition(
            campi,
            auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_TextControlTypeId),
        )
        ha_campo = False
        valore = ""
        fondo = -1
        parti = []
        for hwnd in _finestre_ui_whatsapp():
            titolo = _titolo_finestra(hwnd)
            if titolo:
                parti.append(titolo)
            try:
                win = auto.ElementFromHandle(int(hwnd))
                lista = win.FindAll(uia.TreeScope_Descendants, cond)
            except Exception:
                continue
            _, alto, _, basso = _area_finestra_automazione(hwnd, win)
            limite = alto + (basso - alto) * 0.55
            testi = 0
            for indice in range(int(lista.Length)):
                el = lista.GetElement(indice)
                try:
                    tipo = int(el.CurrentControlType)
                except Exception:
                    continue
                if tipo == int(uia.UIA_TextControlTypeId):
                    testi += 1
                    if testi > 40:
                        continue
                    try:
                        nome = el.CurrentName
                    except Exception:
                        nome = ""
                    if nome:
                        parti.append(str(nome))
                    continue
                sinistra, alto_el, destra, fondo_el = _area_elemento(el)
                larghezza = destra - sinistra
                altezza = fondo_el - alto_el
                if larghezza < 160 or altezza < 18 or altezza > 520:
                    continue
                if fondo_el < limite or fondo_el < fondo:
                    continue
                testo = _valore_elemento(el, uia)
                if testo is None:
                    continue
                ha_campo = True
                fondo = fondo_el
                valore = testo
        if not ha_campo:
            bozza = ""
        elif "10.5" in valore:
            bozza = "BOZZA:" + valore
        else:
            bozza = "VUOTA"
        return bozza, "\n".join(parti)

    risultato = _sul_filo_automazione(calcolo)
    if not risultato:
        return "", ""
    return risultato


def _chat_gia_aperta():
    """Vero se la casella del messaggio c'è: allora si è già dentro."""
    testo = (_testo_bozza() or "").strip()
    return testo.startswith("BOZZA:") or testo == "VUOTA"


def _serve_finestra_accesso():
    if sys.platform == "darwin":
        return _e_schermata_accesso_mac()
    if os.name == "nt":
        return _testo_e_accesso(_leggi_schermata_whatsapp_windows())
    return False


def _leggi_whatsapp_una_volta_mac():
    """Una sola lettura: la casella in basso e i testi per l'accesso."""
    testo = _osascript(
        """
tell application "System Events"
    if not (exists process "WhatsApp") then return "§105§"
    tell process "WhatsApp"
        if (count of windows) is 0 then return "§105§"
        set f to window 1
        set nomi to ""
        try
            set nomi to name of f as text
        end try
        set i to 0
        repeat with t in static texts of f
            set i to i + 1
            if i > 40 then exit repeat
            try
                set nomi to nomi & linefeed & (value of t as text)
            end try
        end repeat
        set bozza to ""
        set haCampo to false
        set migliore to ""
        set miglioreFondo to -1
        repeat with el in text areas of f
            try
                set larghezza to item 1 of (size of el)
                set altezza to item 2 of (size of el)
                set y to item 2 of (position of el)
                set fondo to y + altezza
                if larghezza < 160 or altezza < 18 or altezza > 520 then
                else if fondo > miglioreFondo then
                    set letto to value of el as text
                    set haCampo to true
                    set miglioreFondo to fondo
                    set migliore to letto
                end if
            end try
        end repeat
        if haCampo then
            if migliore contains "10.5" then
                set bozza to "BOZZA:" & migliore
            else
                set bozza to "VUOTA"
            end if
        end if
        return bozza & "§105§" & nomi
    end tell
end tell
""",
        timeout=6,
    ) or "§105§"
    if "§105§" not in testo:
        return "", testo
    bozza, schermo = testo.split("§105§", 1)
    return bozza.strip(), schermo.strip()


def _accesso_desktop_whatsapp_pronto():
    """Se la casella c'è, l'accesso è già fatto. La scansione intera resta solo per il login."""
    global _ultimo_motivo_invio
    if os.name == "nt":
        bozza = _leggi_bozza_whatsapp()
        if bozza == "VUOTA" or str(bozza).startswith("BOZZA:"):
            return True
        schermo = _leggi_schermata_whatsapp_windows()
    else:
        bozza, schermo = _leggi_whatsapp_una_volta_mac()
        if str(bozza).startswith("BOZZA:") or bozza == "VUOTA":
            return True
    if not _testo_e_accesso(schermo):
        return True
    _ultimo_motivo_invio = "Apri WhatsApp manualmente e completa l'accesso prima di riprovare."
    return False


def _attendi_fine_accesso_mac(secondi, progresso=None, da=None, a=None):
    """WhatsApp è sulla pagina di accesso: si aspetta, senza dire che l'invio è fallito."""
    inizio = time.time()
    while time.time() - inizio < secondi:
        if not _whatsapp_in_esecuzione_mac():
            return False
        schermo = _leggi_schermata_whatsapp_mac()
        if _testo_numero_non_valido((schermo or "").lower()):
            return False
        if schermo.strip() and not _e_schermata_accesso_mac(schermo):
            _pausa(0.35)
            if not _e_schermata_accesso_mac():
                return True
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(1.0, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        if not _pausa(0.5):
            return False
    return not _e_schermata_accesso_mac()


def _apri_whatsapp_mac(numero, testo):
    """Apre la chat con il testo già scritto. Su Mac lo fa Launch Services."""
    from urllib.parse import quote
    import subprocess

    indirizzo = "whatsapp://send?phone={numero}&text={testo}".format(
        numero=numero,
        testo=quote(testo, safe=""),
    )
    try:
        subprocess.Popen(
            ["open", indirizzo],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except OSError:
        return False


def _apri_whatsapp_nei_browser(numero, testo):
    """Senza l'app WhatsApp, apre la chat in Safari, Edge e Chrome."""
    from urllib.parse import quote
    import subprocess

    url = "https://web.whatsapp.com/send?phone={numero}&text={testo}".format(
        numero=numero,
        testo=quote(testo, safe=""),
    )
    aperti = 0
    if sys.platform == "darwin":
        browser = (
            ("Safari", "/Applications/Safari.app"),
            ("Microsoft Edge", "/Applications/Microsoft Edge.app"),
            ("Microsoft Edge", os.path.expanduser("~/Applications/Microsoft Edge.app")),
            ("Google Chrome", "/Applications/Google Chrome.app"),
            ("Google Chrome", os.path.expanduser("~/Applications/Google Chrome.app")),
        )
        gia_aperti = set()
        for nome, percorso in browser:
            if nome in gia_aperti or not os.path.isdir(percorso):
                continue
            gia_aperti.add(nome)
            try:
                if subprocess.run(["open", "-a", nome, url], timeout=15).returncode == 0:
                    aperti += 1
            except (OSError, subprocess.TimeoutExpired):
                continue
        return aperti > 0

    programmi = (
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    )
    gia_aperti = set()
    for exe in programmi:
        nome = os.path.basename(exe).lower()
        if nome in gia_aperti or not os.path.isfile(exe):
            continue
        gia_aperti.add(nome)
        try:
            subprocess.Popen([exe, url])
            aperti += 1
        except OSError:
            continue
    return aperti > 0


def _whatsapp_in_esecuzione_mac():
    import subprocess

    try:
        return subprocess.run(["pgrep", "-x", "WhatsApp"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _leggi_dopo_copia_mac():
    """Come la copia di Windows: dopo Comando+C si aspetta che gli appunti cambino."""
    if not _copia_casella_mac(rapido=True):
        return None
    if not _pausa(0.3):
        return None
    return _leggi_appunti_mac() or ""


def _attendi_invio_mac(testo, secondi, progresso=None, da=None, a=None):
    """Come su Windows: partito se la copia non è più il messaggio.

    Se la copia non cambia gli appunti, non conta come invio riuscito.
    Se il messaggio è ancora lì, si torna subito al tentativo successivo.
    """
    if not _pausa(0.45):
        return False
    inizio = time.time()
    while time.time() - inizio < secondi:
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(0.9, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        _appunti_scrivi(_SENTINELLA_APPUNTI)
        letto = _leggi_dopo_copia_mac()
        if letto is not None:
            if _stessa_bozza(letto, testo):
                return False
            if letto and letto != _SENTINELLA_APPUNTI:
                if progresso is not None and a is not None:
                    progresso(a)
                return True
        if not _pausa(0.3):
            return False
    return False


def _osascript_js(script, timeout=8):
    """Esegue JavaScript di macOS. None se il sistema rifiuta il comando."""
    risultato = _esegui_con_barra(
        ["osascript", "-l", "JavaScript", "-"],
        timeout,
        stdin_testo=script,
    )
    if risultato is None or risultato[0] != 0:
        return None
    return risultato[1].strip()


def _id_finestra_javascript():
    """Numero finestra via JavaScript. Sui Mac vecchi, o se è bloccato, non risponde."""
    return _osascript_js(
        """
ObjC.import("CoreGraphics");
var elenco = ObjC.deepUnwrap($.CGWindowListCopyWindowInfo($.kCGWindowListOptionAll, 0));
if (!elenco) return "";
for (var i = 0; i < elenco.length; i++) {
    var finestra = elenco[i];
    var nome = String(finestra.kCGWindowOwnerName || "");
    var livello = Number(finestra.kCGWindowLayer || 0);
    var area = finestra.kCGWindowBounds || {};
    if (nome === "WhatsApp" && livello === 0 && Number(area.Width) > 200 && Number(area.Height) > 200) {
        return String(finestra.kCGWindowNumber);
    }
}
return "";
"""
    )


def _id_finestra_coregraphics():
    """Stesso numero, letto dal sistema. Vale dai Mac vecchi fino a quelli di adesso."""
    try:
        grafica = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        base = ctypes.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
    except OSError:
        return ""
    grafica.CGWindowListCopyWindowInfo.restype = ctypes.c_void_p
    grafica.CGWindowListCopyWindowInfo.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    base.CFArrayGetCount.restype = ctypes.c_long
    base.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    base.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    base.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
    base.CFDictionaryGetValue.restype = ctypes.c_void_p
    base.CFDictionaryGetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    base.CFRelease.argtypes = [ctypes.c_void_p]
    base.CFGetTypeID.restype = ctypes.c_ulong
    base.CFGetTypeID.argtypes = [ctypes.c_void_p]
    base.CFStringGetTypeID.restype = ctypes.c_ulong
    base.CFNumberGetTypeID.restype = ctypes.c_ulong
    base.CFDictionaryGetTypeID.restype = ctypes.c_ulong
    base.CFNumberGetValue.restype = ctypes.c_bool
    base.CFNumberGetValue.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    base.CFStringGetCString.restype = ctypes.c_bool
    base.CFStringGetCString.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32,
    ]

    def simbolo(nome):
        return ctypes.c_void_p.in_dll(grafica, nome).value

    def testo(valore):
        if not valore or base.CFGetTypeID(valore) != base.CFStringGetTypeID():
            return ""
        buffer = ctypes.create_string_buffer(512)
        if not base.CFStringGetCString(valore, buffer, 512, 0x08000100):
            return ""
        return buffer.value.decode("utf-8", "replace")

    def numero(valore):
        if not valore or base.CFGetTypeID(valore) != base.CFNumberGetTypeID():
            return None
        letto = ctypes.c_int64()
        if not base.CFNumberGetValue(valore, 4, ctypes.byref(letto)):
            return None
        return int(letto.value)

    try:
        chiave_nome = simbolo("kCGWindowOwnerName")
        chiave_livello = simbolo("kCGWindowLayer")
        chiave_numero = simbolo("kCGWindowNumber")
    except ValueError:
        return ""
    elenco = grafica.CGWindowListCopyWindowInfo(0, 0)
    if not elenco:
        return ""
    trovato = ""
    try:
        quanti = base.CFArrayGetCount(elenco)
        for indice in range(quanti):
            finestra = base.CFArrayGetValueAtIndex(elenco, indice)
            if not finestra:
                continue
            nome = testo(base.CFDictionaryGetValue(finestra, chiave_nome))
            livello = numero(base.CFDictionaryGetValue(finestra, chiave_livello))
            identificativo = numero(base.CFDictionaryGetValue(finestra, chiave_numero))
            if nome != "WhatsApp" or livello not in (0, None) or not identificativo:
                continue
            trovato = str(identificativo)
            break
    finally:
        base.CFRelease(elenco)
    return trovato


def _id_finestra_whatsapp_mac():
    """Numero della finestra di WhatsApp, anche se è fuori dallo schermo."""
    identificativo = _id_finestra_javascript()
    if identificativo and str(identificativo).isdigit():
        return str(identificativo)
    return _id_finestra_coregraphics()


def _cattura_whatsapp_mac():
    """Foto della finestra. None se macOS non lascia leggere i pixel."""
    from PySide6.QtGui import QImage

    if sys.platform != "darwin":
        return None
    identificativo = _id_finestra_whatsapp_mac()
    if not identificativo or not identificativo.isdigit():
        return None
    import subprocess
    import tempfile

    percorso = os.path.join(tempfile.gettempdir(), "wa_mac_controllo.png")
    # -o toglie l'ombra. Sui Mac che non lo conoscono si riprova senza.
    for argomenti in (
        ["screencapture", "-l", identificativo, "-o", "-x", percorso],
        ["screencapture", "-l", identificativo, "-x", percorso],
    ):
        try:
            risultato = subprocess.run(argomenti, capture_output=True, timeout=6)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if risultato.returncode == 0 and os.path.isfile(percorso):
            break
    else:
        return None
    immagine = QImage(percorso)
    try:
        os.remove(percorso)
    except OSError:
        pass
    if immagine.isNull() or immagine.width() < 200 or immagine.height() < 200:
        return None
    return immagine


def _conta_pixel_mac(immagine, x1, x2, y1, y2, rosso):
    larghezza = immagine.width()
    altezza = immagine.height()
    conto = 0
    for y in range(int(altezza * y1), int(altezza * y2)):
        for x in range(int(larghezza * x1), int(larghezza * x2)):
            pixel = immagine.pixel(x, y)
            rosso_px = (pixel >> 16) & 255
            verde = (pixel >> 8) & 255
            blu = pixel & 255
            if rosso:
                if rosso_px > 170 and rosso_px > verde + 50 and rosso_px > blu + 50:
                    conto += 1
            elif verde > 150 and verde > rosso_px + 40 and verde > blu + 20:
                conto += 1
    return conto


def _guarda_fondo_mac():
    """Una foto sola: pulsante verde e registrazione, come su Windows."""
    global _fondo_cache_mac

    ora = time.time()
    if _fondo_cache_mac is not None and ora - _fondo_cache_mac[0] < 0.35:
        return _fondo_cache_mac[1]
    immagine = _cattura_whatsapp_mac()
    if immagine is None:
        esito = {"verde": None, "registra": False}
    else:
        esito = {
            "verde": _conta_pixel_mac(immagine, 0.90, 0.97, 0.88, 0.97, False) >= 200,
            "registra": _conta_pixel_mac(immagine, 0.42, 0.58, 0.91, 0.97, True) > 80,
        }
    _fondo_cache_mac = (time.time(), esito)
    return esito


def _verde_mac():
    """True se il tasto verde c'è, False se la foto c'è e il tasto no, None se non si vede."""
    return _guarda_fondo_mac()["verde"]


def _registrazione_mac():
    """Vero solo se nella foto si vede il pallino rosso della registrazione."""
    return bool(_guarda_fondo_mac()["registra"])


def _annulla_registrazione_mac():
    """Butta via il vocale con Esc, senza cliccare il microfono."""
    global _fondo_cache_mac
    _fondo_cache_mac = None
    _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        key code 53
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=4,
    )


def _bozza_letta_mac(testo):
    """Vero se il messaggio è proprio nella casella, non in una chat vecchia."""
    _clicca_casella_mac()
    time.sleep(0.15)
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    letto = _leggi_dopo_copia_mac()
    if letto and _stessa_bozza(letto, testo):
        return True
    schermo = _osascript(_script_casella_mac(False), timeout=6) or ""
    if schermo.startswith("BOZZA:") and (
        _stessa_bozza(schermo[6:], testo) or "10.5" in schermo
    ):
        return True
    return False


def _campo_ha_questo_messaggio_mac(testo):
    """True se in casella c'è questo messaggio, False se ce n'è un altro, None se non si legge."""
    _clicca_casella_mac()
    time.sleep(0.12)
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    letto = _leggi_dopo_copia_mac()
    if letto and letto != _SENTINELLA_APPUNTI:
        if _stessa_bozza(letto, testo):
            return True
        if "10.5" in letto:
            return False
    schermo = _osascript(_script_casella_mac(False), timeout=6) or ""
    if schermo.startswith("BOZZA:"):
        corpo = schermo[6:]
        if _stessa_bozza(corpo, testo):
            return True
        if "10.5" in corpo:
            return False
    return None


def _testo_in_casella_mac(testo):
    if _campo_ha_questo_messaggio_mac(testo) is True:
        return True
    if _verde_mac() is True:
        return True
    return _bozza_letta_mac(testo)


def _testo_uscito_mac(testo, visto_verde):
    """Vero se questo messaggio non è più nella casella. La casella vuota conta come uscito."""
    verde = _verde_mac()
    if verde is True:
        return False
    if visto_verde and verde is False:
        return True
    _clicca_casella_mac()
    time.sleep(0.12)
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    letto = _leggi_dopo_copia_mac()
    if letto is None or letto == _SENTINELLA_APPUNTI:
        return False
    if _stessa_bozza(letto, testo):
        return False
    return True


def _svuota_bozza_mac():
    """Toglie il testo già presente. True solo se la casella resta vuota."""
    if _verde_mac() is not True:
        return _verde_mac() is False
    _clicca_casella_mac()
    time.sleep(0.2)
    _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        keystroke "a" using command down
        key code 51
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=4,
    )
    time.sleep(0.25)
    return _verde_mac() is False


def _aspetta_messaggio_nel_campo_mac(testo, secondi):
    """Vero appena questo messaggio è nella casella. Il pulsante verde non è obbligatorio."""
    fine = time.time() + secondi
    while time.time() < fine:
        if _registrazione_mac():
            _annulla_registrazione_mac()
        stato = _campo_ha_questo_messaggio_mac(testo)
        if stato is True or _verde_mac() is True:
            return True
        if stato is False:
            return False
        _attesa_invio(0.2)
    return False


def _apri_chat_con_testo_mac(numero, testo):
    """Apre la chat con il testo già scritto dal link di WhatsApp.

    Non legge la casella prima dell'invio: selezionare tutto sposta il cursore
    e Invio non parte più.
    """
    global _bozza_gia_scritta
    _attiva_whatsapp_mac()
    if not _apri_whatsapp_mac(numero, testo):
        return False
    _bozza_gia_scritta = (numero, testo)
    _fase_invio("scrittura")
    _attesa_invio(1.6)
    return True


def _aspetta_verde_mac(secondi):
    """Vero solo se compare il pulsante verde, come l'attesa di Windows."""
    global _fondo_cache_mac

    fine = time.time() + secondi
    while time.time() < fine:
        _fondo_cache_mac = None
        if _registrazione_mac():
            _annulla_registrazione_mac()
        if _verde_mac() is True:
            return True
        _attesa_invio(0.15)
    return False


def _messaggio_uscito_mac(secondi):
    """Una foto: vero appena il pulsante verde non c'è più."""
    global _fondo_cache_mac

    limite = time.time() + max(0.2, secondi)
    _attesa_invio(0.2)
    while True:
        _fondo_cache_mac = None
        if _registrazione_mac():
            _annulla_registrazione_mac()
            return False
        if _verde_mac() is False:
            return True
        if time.time() >= limite:
            return False
        _attesa_invio(0.12)


def _clicca_verde_mac():
    """Clic vero sul pulsante verde in basso a destra, se è visibile."""
    if _verde_mac() is not True:
        return False
    finestra = _rettangolo_finestra_mac()
    if finestra is None:
        return False
    fx, fy, fw, fh = finestra
    # Stessa zona usata da _guarda_fondo_mac per trovare il verde.
    return _clicca_punto_mac(fx + (fw * 0.935), fy + (fh * 0.925))


def _clicca_nel_testo_mac():
    """Clic nella casella, a sinistra del cerchio verde, così Invio finisce sul messaggio."""
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
delay 0.2
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return "no"
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        if px < -3000 or py < -3000 then return "no"
        set frontmost to true
    end tell
    delay 0.1
    click at {px + (w * 0.68), py + h - 36}
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=8,
    )
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "ok"


def _stato_bozza_mac(testo):
    """«uscita» se il messaggio non è più in casella, «presente» se c'è ancora.

    «sconosciuta» se non si riesce a leggere. Il verde sparito conta come uscito.
    """
    verde = _verde_mac()
    if verde is False:
        return "uscita"
    originale = _leggi_appunti_mac()
    try:
        if not _clicca_nel_testo_mac():
            return "presente" if verde is True else "sconosciuta"
        _appunti_scrivi(_SENTINELLA_APPUNTI)
        letto = _leggi_dopo_copia_mac()
    finally:
        _ripristina_appunti_mac(originale or "")
    if letto and letto != _SENTINELLA_APPUNTI:
        if _stessa_bozza(letto, testo):
            return "presente"
        if "10.5" not in letto or len(letto) > len(testo or "") + 80:
            return "uscita" if verde is not True else "sconosciuta"
        return "presente"
    if letto == "":
        return "uscita"
    if verde is True:
        return "presente"
    return "sconosciuta"


def _premi_pulsante_verde_mac():
    """Preme il cerchio verde accanto alla casella, non un punto a caso sul bordo.

    Prima il pulsante vero, quello a destra del testo. Se WhatsApp non lo
    espone, un clic sul bordo destro della casella, dove nella foto c'è la freccia.
    """
    uscita = _osascript(
        """
global miglioreX, miglioreY, miglioreL, miglioreA, trovataCampo, visti
global miglioreCx, miglioreCy, trovatoPulsante
set trovataCampo to false
set trovatoPulsante to false
set miglioreCx to -1
set miglioreCy to -1
set miglioreX to 0
set miglioreY to 0
set miglioreL to 0
set miglioreA to 0
set visti to 0

on nomeDi(el)
    set nome to ""
    try
        set nome to description of el as text
    end try
    if nome is "" then
        try
            set nome to name of el as text
        end try
    end if
    return nome
end nomeDi

on consideraCampo(el)
    global miglioreX, miglioreY, miglioreL, miglioreA, trovataCampo
    try
        set ruolo to role of el as text
    on error
        return
    end try
    if ruolo is not "AXTextArea" and ruolo is not "AXTextField" then return
    try
        set x to item 1 of (position of el)
        set y to item 2 of (position of el)
        set l to item 1 of (size of el)
        set a to item 2 of (size of el)
        set letto to value of el as text
    on error
        return
    end try
    if l < 160 or a < 18 or a > 520 then return
    if not (letto contains "10.5") then return
    if trovataCampo and (y + a) < (miglioreY + miglioreA) then return
    set miglioreX to x
    set miglioreY to y
    set miglioreL to l
    set miglioreA to a
    set trovataCampo to true
end consideraCampo

on consideraPulsante(el, destra, fondo)
    global miglioreCx, miglioreCy, trovatoPulsante
    try
        if (role of el as text) is not "AXButton" then return
        set bx to item 1 of (position of el)
        set by to item 2 of (position of el)
        set bw to item 1 of (size of el)
        set bh to item 2 of (size of el)
    on error
        return
    end try
    if bw < 16 or bh < 16 or bw > 72 or bh > 72 then return
    set cx to bx + (bw / 2)
    set cy to by + (bh / 2)
    if cx < (destra - 8) or cx > (destra + 90) then return
    if cy < (fondo - 60) or cy > (fondo + 28) then return
    set nome to my nomeDi(el)
    if nome contains "emoji" or nome contains "Emoji" or nome contains "microfon" or nome contains "alleg" or nome contains "attach" or nome contains "sticker" or nome contains "Sticker" or nome contains "registr" then return
    if cx < miglioreCx then return
    set miglioreCx to cx
    set miglioreCy to cy
    set trovatoPulsante to el
end consideraPulsante

on visita(el, livello, fase, destra, fondo)
    global visti
    if visti > 500 or livello > 12 then return
    set visti to visti + 1
    if fase is "campo" then
        my consideraCampo(el)
    else
        my consideraPulsante(el, destra, fondo)
    end if
    try
        set figli to UI elements of el
    on error
        return
    end try
    repeat with i from (count of figli) to 1 by -1
        my visita(item i of figli, livello + 1, fase, destra, fondo)
    end repeat
end visita

tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        try
            set value of attribute "AXManualAccessibility" to true
        end try
        try
            set value of attribute "AXEnhancedUserInterface" to true
        end try
        if (count of windows) is 0 then return "no"
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        if px < -3000 or py < -3000 then return "no"
        set frontmost to true
        set my visti to 0
        my visita(f, 0, "campo", 0, 0)
        set azione to "CLICCO"
        if my trovataCampo then
            set my visti to 0
            my visita(f, 0, "pulsante", (my miglioreX) + (my miglioreL), (my miglioreY) + (my miglioreA))
            if my trovatoPulsante is not false then
                try
                    perform action "AXPress" of my trovatoPulsante
                    set azione to "PREMUTO"
                end try
            end if
            if azione is not "PREMUTO" then
                if my miglioreCx > 0 then
                    set clicX to my miglioreCx
                    set clicY to my miglioreCy
                else
                    set clicX to (my miglioreX) + (my miglioreL) + 26
                    set clicY to (my miglioreY) + (my miglioreA) - 22
                end if
            end if
        else
            set clicX to px + w - 50
            set clicY to py + h - 48
        end if
    end tell
    if azione is "CLICCO" then
        delay 0.1
        click at {clicX, clicY}
        set azione to "CLICCATO"
    end if
end tell
return azione
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=12,
    )
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita in ("PREMUTO", "CLICCATO")


def _invia_con_tasto_invio_mac(testo, progresso=None):
    """Come su Windows: fuoco sulla casella, Invio vero, e si controlla che il testo esca.

    Se Invio non manda, parte Comando+Invio (è il Ctrl+Invio di Windows).
    Se il testo è ancora lì, si preme il cerchio verde una volta sola.
    """
    global _bozza_gia_scritta, _ultimo_motivo_invio
    _fase_invio("invio")
    if _registrazione_mac():
        _annulla_registrazione_mac()
    if not _clicca_nel_testo_mac():
        if not _ultimo_motivo_invio:
            _ultimo_motivo_invio = (
                "Mac non è riuscito a entrare nella casella di WhatsApp. "
                "Controlla Accessibilità per il programma 10.5."
            )
        return False
    _attesa_invio(0.12)
    if not _premi_tasto_reale_mac(36):
        _ultimo_motivo_invio = "Mac non è riuscito a premere Invio dentro WhatsApp."
        return False
    _attesa_invio(0.45, 0.82)
    if _registrazione_mac():
        _annulla_registrazione_mac()
        return False
    stato = _stato_bozza_mac(testo)
    if stato == "uscita":
        _bozza_gia_scritta = None
        if progresso is not None:
            progresso(0.9)
        return True
    if stato == "presente":
        if not _premi_tasto_reale_mac(36, comando=True):
            _ultimo_motivo_invio = "Mac non è riuscito a premere Invio dentro WhatsApp."
            return False
        _attesa_invio(0.4)
        if _registrazione_mac():
            _annulla_registrazione_mac()
            return False
        stato = _stato_bozza_mac(testo)
        if stato == "uscita":
            _bozza_gia_scritta = None
            if progresso is not None:
                progresso(0.9)
            return True
    if not _premi_pulsante_verde_mac():
        if not _ultimo_motivo_invio:
            _ultimo_motivo_invio = (
                "Mac non è riuscito a premere il pulsante verde di WhatsApp. "
                "Controlla Accessibilità per il programma 10.5."
            )
        return False
    _attesa_invio(0.45, 0.9)
    if _registrazione_mac():
        _annulla_registrazione_mac()
        return False
    if _stato_bozza_mac(testo) == "presente":
        _ultimo_motivo_invio = (
            "Il messaggio è rimasto nella casella di WhatsApp. "
            "Il pulsante verde non è stato premuto."
        )
        return False
    _bozza_gia_scritta = None
    if progresso is not None:
        progresso(0.9)
    return True


def _premi_invio_mac(testo, progresso=None, gia_pronto=False):
    """Preme Invio sulla chat visibile, senza cliccare il microfono."""
    del gia_pronto
    return _invia_con_tasto_invio_mac(testo, progresso)


def _clicca_casella_mac():
    """Mette il cursore nella casella in basso, sulla finestra visibile di WhatsApp."""
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return "no"
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        if px < -3000 or py < -3000 then return "no"
    end tell
    tell process "WhatsApp" to set frontmost to true
    click at {px + (w * 0.58), py + (h * 0.93)}
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=6,
    )
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "ok"


def _invio_mac(comando, rapido=False):
    """Manda Invio a WhatsApp con la finestra visibile e davanti."""
    del rapido
    modificatore = " using command down" if comando else ""
    script = """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        key code 36__MOD__
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac())
    uscita = _osascript(script.replace("__MOD__", modificatore), timeout=4)
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "ok"


def _leggi_appunti_mac():
    return _appunti_letti()


def _ripristina_appunti_mac(testo):
    _appunti_scrivi(testo)


def _copia_casella_mac(rapido=False):
    """Copia il testo della casella, con WhatsApp visibile e davanti."""
    del rapido
    script = """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        keystroke "a" using command down
        delay 0.05
        keystroke "c" using command down
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac())
    uscita = _osascript(script, timeout=4)
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "ok"


def _casella_vuota_dagli_appunti():
    """Vero se, copiando la casella, il messaggio non c'è più."""
    if not _copia_casella_mac():
        return False
    return "10.5" not in _leggi_appunti_mac()


def _invia_dagli_appunti_mac():
    """Legge la casella dagli appunti quando WhatsApp non la espone al sistema."""
    inizio = time.time()
    pronta = False
    while time.time() - inizio < 8:
        if _copia_casella_mac() and "10.5" in _leggi_appunti_mac():
            pronta = True
            break
        if not _pausa(0.3):
            return False
    if not pronta:
        return False
    if not _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    tell process "WhatsApp"
__MOSTRA__
        key code 36
    end tell
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=8,
    ):
        return False
    inizio = time.time()
    while time.time() - inizio < 6:
        if _copia_casella_mac() and "10.5" not in _leggi_appunti_mac():
            return True
        if not _pausa(0.3):
            return False
    return False


def _tasto_invio_mac():
    uscita = _osascript(_script_casella_mac(True), timeout=18)
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    testo = uscita or ""
    return testo == "PREMUTO" or testo == "VUOTA"


def _script_casella_mac(premi):
    """Legge la casella in basso. Se premi è vero e il testo c'è, clicca e manda Invio."""
    return """
global miglioreTesto, devePremere, visti, soglia, haCampo, miglioreFondo
set haCampo to false
set miglioreTesto to ""
set miglioreFondo to -1
set devePremere to __PREMI__
set visti to 0
set soglia to 0

on considera(el)
    global miglioreTesto, soglia, haCampo, miglioreFondo
    try
        set ruolo to role of el as text
    on error
        return
    end try
    if ruolo is not "AXTextArea" and ruolo is not "AXTextField" then return
    try
        set larghezza to item 1 of (size of el)
        set altezza to item 2 of (size of el)
        set y to item 2 of (position of el)
    on error
        return
    end try
    set fondo to y + altezza
    if larghezza < 160 or altezza < 18 or altezza > 520 or fondo < soglia then return
    if fondo < miglioreFondo then return
    try
        set letto to value of el as text
    on error
        return
    end try
    set haCampo to true
    set miglioreFondo to fondo
    set miglioreTesto to letto
    if letto contains "10.5" then
        try
            set value of attribute "AXFocused" of el to true
        end try
        try
            set focused of el to true
        end try
        try
            click el
        end try
    end if
end considera

on valeLaPena(el)
    global soglia
    try
        set y to item 2 of (position of el)
        set altezza to item 2 of (size of el)
    on error
        return true
    end try
    if (y + altezza) < soglia then return false
    if altezza > 420 and y < (soglia - 40) then return false
    return true
end valeLaPena

on visita(el, livello)
    global visti
    if visti > 400 or livello > 10 then return
    set visti to visti + 1
    my considera(el)
    try
        set figli to UI elements of el
        set quanti to count of figli
    on error
        return
    end try
        repeat with i from quanti to 1 by -1
            set figlio to item i of figli
            if livello < 2 or my valeLaPena(figlio) then
                my visita(figlio, livello + 1)
            end if
        end repeat
    end visita

tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
__MOSTRA__
        try
            set value of attribute "AXManualAccessibility" to true
        end try
        try
            set value of attribute "AXEnhancedUserInterface" to true
        end try
        if (count of windows) is 0 then return ""
        set finestra to window 1
        set cima to item 2 of (position of finestra)
        set alta to item 2 of (size of finestra)
        set my soglia to cima + (alta * 0.58)
        try
            my considera(focused text area)
        end try
        try
            my considera(focused text field)
        end try
        my visita(finestra, 0)
        if my haCampo and my devePremere and (my miglioreTesto contains "10.5") then
            set frontmost to true
            delay 0.15
            key code 36
            return "PREMUTO"
        end if
    end tell
end tell
if haCampo and (miglioreTesto contains "10.5") then return "BOZZA:" & miglioreTesto
if haCampo then return "VUOTA"
return ""
""".replace("__PREMI__", "true" if premi else "false").replace(
        "__MOSTRA__", _blocco_mostra_whatsapp_mac()
    )


def _script_invia_mac():
    """Dentro WhatsApp: trova il pulsante Invia vero e lo preme, come fa Windows."""
    return """
global trovato, visti
set trovato to false
set visti to 0

on nomePulsante(el)
    set testoPulsante to ""
    try
        set testoPulsante to (description of el as text)
    end try
    if testoPulsante is "" then
        try
            set testoPulsante to (title of el as text)
        end try
    end if
    if testoPulsante is "" then
        try
            set testoPulsante to (help of el as text)
        end try
    end if
    if testoPulsante is "" then
        try
            set testoPulsante to (name of el as text)
        end try
    end if
    return testoPulsante
end nomePulsante

on visita(el, livello)
    global trovato, visti
    if trovato or visti > 500 or livello > 12 then return
    set visti to visti + 1
    try
        if role of el is "AXButton" then
            set t to my nomePulsante(el) as text
            if t contains "Invia" or t contains "Send" or t contains "invia" or t contains "send" then
                if not (t contains "registr") and not (t contains "alleg") and not (t contains "attach") and not (t contains "voice") and not (t contains "microfon") and not (t contains "Emoji") and not (t contains "emoji") then
                    perform action "AXPress" of el
                    set trovato to true
                    return
                end if
            end if
        end if
    end try
    try
        set figli to UI elements of el
        set quanti to count of figli
    on error
        return
    end try
    repeat with i from quanti to 1 by -1
        my visita(item i of figli, livello + 1)
        if trovato then return
    end repeat
end visita

tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        try
            set value of attribute "AXManualAccessibility" to true
        end try
        try
            set value of attribute "AXEnhancedUserInterface" to true
        end try
        if (count of windows) is 0 then return "no"
        set finestra to window 1
        try
            my visita(focused text area, 0)
        end try
        if not trovato then my visita(finestra, 0)
        if not trovato then
            -- Fallback: pulsante in basso a destra, dove sta Invia quando c'è testo.
            set px to item 1 of (position of finestra)
            set py to item 2 of (position of finestra)
            set lw to item 1 of (size of finestra)
            set lh to item 2 of (size of finestra)
            try
                set lista to entire contents of finestra
            on error
                set lista to {}
            end try
            repeat with el in lista
                try
                    if role of el is "AXButton" then
                        set bx to item 1 of (position of el)
                        set by to item 2 of (position of el)
                        set bw to item 1 of (size of el)
                        set bh to item 2 of (size of el)
                        if bx > (px + (lw * 0.88)) and by > (py + (lh * 0.84)) and bw > 12 and bw < 140 and bh > 12 and bh < 140 then
                            set t to my nomePulsante(el) as text
                            if not (t contains "registr") and not (t contains "alleg") and not (t contains "attach") and not (t contains "voice") and not (t contains "microfon") and not (t contains "Emoji") and not (t contains "emoji") and not (t contains "Sticker") and not (t contains "sticker") then
                                perform action "AXPress" of el
                                return "PREMUTO"
                            end if
                        end if
                    end if
                end try
            end repeat
        end if
        if trovato then return "PREMUTO"
    end tell
end tell
return "NESSUNO"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac())


def _clicca_invia_mac():
    """Preme il pulsante Invia dell'interfaccia con Accessibilità.

    Prima si cliccava per coordinate e si finiva sul microfono: qui si preme
    l'elemento vero, quindi non parte un audio e non serve il fuoco della tastiera.
    """
    uscita = _osascript(_script_invia_mac(), timeout=12)
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "PREMUTO"


def _clicca_punto_mac(x, y):
    """Clic sul punto della finestra di WhatsApp.

    Le coordinate arrivano da System Events, con l'origine in alto a sinistra.
    Il clic deve usare lo stesso sistema: un evento CoreGraphics costruito da
    Python sposta il punto e non colpisce il pulsante Invia.
    """
    try:
        px = int(round(float(x)))
        py = int(round(float(y)))
    except (TypeError, ValueError):
        return False
    if px < -8000 or py < -8000 or px > 20000 or py > 20000:
        return False
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return "no"
    tell process "WhatsApp"
__MOSTRA__
        set frontmost to true
    end tell
    delay 0.12
    click at {__X__, __Y__}
end tell
return "ok"
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()).replace(
            "__X__", str(px)
        ).replace("__Y__", str(py)),
        timeout=6,
    )
    if uscita is None and _mac_manca_permesso_controllo():
        global _ultimo_motivo_invio
        _ultimo_motivo_invio = "permesso"
    return uscita == "ok"


def _premi_tasto_reale_mac(codice, comando=False):
    """Premi e rilascia un tasto con gli eventi veri di macOS, come fa Windows.

    Il codice 36 è Invio. Con comando=True è Comando+Invio, l'equivalente
    del Ctrl+Invio che su Windows manda anche se Invio va a capo.
    """
    try:
        grafica = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
    except OSError:
        return False
    grafica.CGEventSourceCreate.restype = ctypes.c_void_p
    grafica.CGEventSourceCreate.argtypes = [ctypes.c_int32]
    grafica.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
    grafica.CGEventCreateKeyboardEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool,
    ]
    grafica.CGEventSetFlags.restype = None
    grafica.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
    grafica.CGEventPost.restype = None
    grafica.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    grafica.CFRelease.restype = None
    grafica.CFRelease.argtypes = [ctypes.c_void_p]

    fonte = grafica.CGEventSourceCreate(1)
    # kCGEventFlagMaskCommand
    bandiere = 0x00100000 if comando else 0
    for giu in (True, False):
        evento = grafica.CGEventCreateKeyboardEvent(fonte, int(codice), giu)
        if not evento:
            if fonte:
                grafica.CFRelease(fonte)
            return False
        if comando:
            grafica.CGEventSetFlags(evento, bandiere)
        grafica.CGEventPost(0, evento)
        grafica.CFRelease(evento)
        time.sleep(0.05)
    if fonte:
        grafica.CFRelease(fonte)
    return True


def _rettangolo_casella_mac():
    """Posizione della casella di testo in basso: (x, y, larghezza, altezza)."""
    uscita = _osascript(
        """
global miglioreFondo, miglioreX, miglioreY, miglioreL, miglioreA, trovata, soglia, visti
set miglioreFondo to -1
set miglioreX to 0
set miglioreY to 0
set miglioreL to 0
set miglioreA to 0
set trovata to false
set visti to 0

on considera(el)
    global miglioreFondo, miglioreX, miglioreY, miglioreL, miglioreA, trovata, soglia
    try
        set ruolo to role of el as text
    on error
        return
    end try
    if ruolo is not "AXTextArea" and ruolo is not "AXTextField" then return
    try
        set x to item 1 of (position of el)
        set y to item 2 of (position of el)
        set l to item 1 of (size of el)
        set a to item 2 of (size of el)
        set letto to value of el as text
    on error
        return
    end try
    if l < 160 or a < 18 or a > 520 then return
    if (y + a) < soglia then return
    if (y + a) < miglioreFondo then return
    if not (letto contains "10.5") then return
    set miglioreFondo to y + a
    set miglioreX to x
    set miglioreY to y
    set miglioreL to l
    set miglioreA to a
    set trovata to true
end considera

on visita(el, livello)
    global visti
    if visti > 500 or livello > 12 then return
    set visti to visti + 1
    my considera(el)
    try
        set figli to UI elements of el
        set quanti to count of figli
    on error
        return
    end try
    repeat with i from quanti to 1 by -1
        my visita(item i of figli, livello + 1)
    end repeat
end visita

tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
__MOSTRA__
        try
            set value of attribute "AXManualAccessibility" to true
        end try
        try
            set value of attribute "AXEnhancedUserInterface" to true
        end try
        if (count of windows) is 0 then return ""
        set finestra to window 1
        set cima to item 2 of (position of finestra)
        set alta to item 2 of (size of finestra)
        set my soglia to cima + (alta * 0.58)
        try
            my considera(focused text area)
        end try
        my visita(finestra, 0)
        if my trovata then return (miglioreX & "," & miglioreY & "," & miglioreL & "," & miglioreA)
    end tell
end tell
return ""
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=12,
    )
    if not uscita:
        return None
    try:
        x, y, larghezza, altezza = (
            float(parte.strip()) for parte in uscita.split(",", 3)
        )
    except ValueError:
        return None
    return (x, y, larghezza, altezza)


def _punto_casella_mac():
    """Centro della casella di testo. Se non si legge, usa la finestra."""
    rettangolo = _rettangolo_casella_mac()
    if rettangolo is not None:
        x, y, larghezza, altezza = rettangolo
        return (x + (larghezza * 0.5), y + (altezza * 0.5))
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return ""
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        return (px + (w * 0.58)) & "," & (py + (h * 0.93))
    end tell
end tell
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=6,
    )
    if not uscita or "," not in uscita:
        return None
    try:
        x, y = (float(parte.strip()) for parte in uscita.split(",", 1))
    except ValueError:
        return None
    if x < -8000 or y < -8000 or x > 20000 or y > 20000:
        return None
    return (x, y)


def _clicca_casella_reale_mac():
    """Clic vero del mouse nel punto della casella di testo, come una persona."""
    punto = _punto_casella_mac()
    if not punto:
        return False
    return _clicca_punto_mac(punto[0], punto[1])


def _rettangolo_finestra_mac():
    """Posizione della finestra di WhatsApp: (x, y, larghezza, altezza)."""
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return ""
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        return px & "," & py & "," & w & "," & h
    end tell
end tell
return ""
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=6,
    )
    if not uscita:
        return None
    try:
        x, y, larghezza, altezza = (
            float(parte.strip()) for parte in uscita.split(",", 3)
        )
    except ValueError:
        return None
    return (x, y, larghezza, altezza)


def _clicca_invia_coordinate_mac():
    """Clic vero sul pulsante Invia, subito a destra della casella di testo."""
    rettangolo = _rettangolo_casella_mac()
    if rettangolo is not None:
        x, y, larghezza, altezza = rettangolo
        x_pulsante = x + larghezza + 36
        y_pulsante = y + (altezza * 0.5)
        finestra = _rettangolo_finestra_mac()
        if finestra is not None:
            fx, fy, fw, fh = finestra
            # Resta dentro la finestra: il pulsante è al bordo destro del riquadro.
            x_pulsante = min(x_pulsante, fx + fw - 28)
            y_pulsante = min(max(y_pulsante, fy + 10), fy + fh - 10)
        return _clicca_punto_mac(x_pulsante, y_pulsante)
    uscita = _osascript(
        """
tell application "WhatsApp" to activate
tell application "System Events"
    if not (exists process "WhatsApp") then return ""
    tell process "WhatsApp"
__MOSTRA__
        if (count of windows) is 0 then return ""
        set f to window 1
        set px to item 1 of (position of f)
        set py to item 2 of (position of f)
        set w to item 1 of (size of f)
        set h to item 2 of (size of f)
        return (px + (w * 0.945)) & "," & (py + (h * 0.935))
    end tell
end tell
""".replace("__MOSTRA__", _blocco_mostra_whatsapp_mac()),
        timeout=6,
    )
    if not uscita or "," not in uscita:
        return False
    try:
        x, y = (float(parte.strip()) for parte in uscita.split(",", 1))
    except ValueError:
        return False
    if x < -8000 or y < -8000 or x > 20000 or y > 20000:
        return False
    return _clicca_punto_mac(x, y)


def _testo_bozza():
    """BOZZA: se il messaggio è nella casella in basso, VUOTA se quella casella è leggibile e vuota."""
    if sys.platform == "darwin":
        return _osascript(_script_casella_mac(False), timeout=18) or ""
    if os.name != "nt":
        return ""
    return _testo_bozza_windows()


def _testo_bozza_windows():
    """La casella è il campo modificabile più in basso di WhatsApp, non la chat sopra."""
    def calcolo(auto, uia):
        c1 = auto.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId, uia.UIA_EditControlTypeId,
        )
        c2 = auto.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId, uia.UIA_DocumentControlTypeId,
        )
        cond = auto.CreateOrCondition(c1, c2)
        ha_campo = False
        valore = ""
        fondo = -1
        for hwnd in _finestre_ui_whatsapp():
            try:
                win = auto.ElementFromHandle(int(hwnd))
                lista = win.FindAll(uia.TreeScope_Descendants, cond)
            except Exception:
                continue
            _, alto, _, basso = _area_finestra_automazione(hwnd, win)
            limite = alto + (basso - alto) * 0.55
            for indice in range(int(lista.Length)):
                el = lista.GetElement(indice)
                sinistra, alto_el, destra, fondo_el = _area_elemento(el)
                larghezza = destra - sinistra
                altezza = fondo_el - alto_el
                if larghezza < 160 or altezza < 18 or altezza > 520:
                    continue
                if fondo_el < limite or fondo_el < fondo:
                    continue
                testo = _valore_elemento(el, uia)
                if testo is None:
                    continue
                ha_campo = True
                fondo = fondo_el
                valore = testo
        if not ha_campo:
            return ""
        if "10.5" in valore:
            return "BOZZA:" + valore
        return "VUOTA"

    return (_sul_filo_automazione(calcolo) or "").strip()


def _clicca_invia_windows(testo_atteso=None):
    """Restituisce False se il pulsante manca, None se il clic è incerto.

    Restituisce "bozza_diversa" se il testo atteso non è nella casella.
    """
    def invoca(el, uia):
        try:
            grezzo = el.GetCurrentPattern(uia.UIA_InvokePatternId)
            pattern = grezzo.QueryInterface(uia.IUIAutomationInvokePattern)
        except Exception:
            return False
        try:
            pattern.Invoke()
        except Exception:
            return None
        return True

    def calcolo(auto, uia):
        if testo_atteso is not None:
            casella = _trova_casella_messaggio(auto, uia)
            testo = _valore_elemento(casella, uia) if casella is not None else None
            if not _bozza_contiene_messaggio("BOZZA:" + (testo or ""), testo_atteso):
                return "bozza_diversa"
        cond = auto.CreateOrCondition(
            auto.CreatePropertyCondition(uia.UIA_NamePropertyId, "Invia"),
            auto.CreatePropertyCondition(uia.UIA_NamePropertyId, "Send"),
        )
        for hwnd in _finestre_ui_whatsapp():
            try:
                el = auto.ElementFromHandle(int(hwnd)).FindFirst(
                    uia.TreeScope_Descendants, cond,
                )
            except Exception:
                continue
            if el is not None:
                esito = invoca(el, uia)
                if esito is not False:
                    return esito
        return False

    return _sul_filo_automazione(calcolo)


def _appunti_windows(scrivi=None):
    """Appunti Unicode: Qt evita gli errori di codifica di PowerShell su emoji e accenti."""
    if scrivi is None:
        return _appunti_letti()
    _appunti_scrivi(scrivi)
    return ""


def _invia_input_windows(azioni):
    """Manda tasti con lo scan code. WhatsApp ignora keybd_event senza scan code.

    azioni è una sequenza di (codice tasto, premuto).
    """
    import ctypes
    from ctypes import wintypes

    if not azioni or os.name != "nt":
        return False
    user32 = _user32()
    if not getattr(_user32, "input_pronto", False):
        user32.SendInput.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
        user32.SendInput.restype = wintypes.UINT
        _user32.input_pronto = True

    extra = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", extra),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", extra),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class INPUTUNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", INPUTUNION)]

    # Frecce e tasti di posizione: il codice hardware ha il prefisso esteso.
    estesi = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C}
    blocchi = (INPUT * len(azioni))()
    for indice, (tasto, premuto) in enumerate(azioni):
        scan = user32.MapVirtualKeyW(tasto, 0) & 0xFF
        flags = 0
        if tasto in estesi:
            flags |= 0x0001
        if not premuto:
            flags |= 0x0002
        blocchi[indice].type = 1
        blocchi[indice].u.ki.wVk = tasto
        blocchi[indice].u.ki.wScan = scan
        blocchi[indice].u.ki.dwFlags = flags
        blocchi[indice].u.ki.time = 0
        blocchi[indice].u.ki.dwExtraInfo = 0
    inviati = user32.SendInput(len(azioni), ctypes.byref(blocchi), ctypes.sizeof(INPUT))
    return inviati == len(azioni)


def _rilascia_tasti_windows(*tasti):
    _invia_input_windows([(tasto, False) for tasto in tasti])


def _rilascia_modificatori_windows():
    """Molla Ctrl, Alt, Maiusc e il tasto Windows, così non si apre il pannello emoji."""
    _rilascia_tasti_windows(0x11, 0xA2, 0xA3, 0x10, 0xA0, 0xA1, 0x12, 0xA4, 0xA5, 0x5B, 0x5C)


def _premi_con_ctrl_windows(tasto):
    """Ctrl+tasto in un solo invio, con il rilascio anche se un passaggio si interrompe."""
    try:
        _invia_input_windows([
            (0x11, True),
            (tasto, True),
            (tasto, False),
            (0x11, False),
        ])
    finally:
        _rilascia_tasti_windows(tasto, 0x11)
    QApplication.processEvents()


def _copia_casella_windows():
    """Seleziona tutto e copia, nella finestra che è davanti."""
    try:
        _premi_con_ctrl_windows(0x41)
        time.sleep(0.08)
        _premi_con_ctrl_windows(0x43)
        time.sleep(0.3)
        QApplication.processEvents()
        return True
    finally:
        _rilascia_tasti_windows(0x41, 0x43, 0x11)


def _premi_tasto_windows(vk):
    try:
        _invia_input_windows([(vk, True)])
        time.sleep(0.02)
        _invia_input_windows([(vk, False)])
    finally:
        _rilascia_tasti_windows(vk)
    QApplication.processEvents()


def _scrivi_unicode(carattere):
    """Scrive un carattere nella finestra davanti, senza passare dagli appunti."""
    import ctypes
    from ctypes import wintypes

    if not carattere or os.name != "nt":
        return False
    user32 = _user32()
    if not getattr(_user32, "input_pronto", False):
        user32.SendInput.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
        user32.SendInput.restype = wintypes.UINT
        _user32.input_pronto = True
    extra = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", extra),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", extra),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class INPUTUNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", INPUTUNION)]

    codice = ord(carattere[0])
    blocchi = (INPUT * 2)()
    for indice, premuto in enumerate((True, False)):
        blocchi[indice].type = 1
        blocchi[indice].u.ki.wVk = 0
        blocchi[indice].u.ki.wScan = codice
        blocchi[indice].u.ki.dwFlags = 0x0004 if premuto else 0x0004 | 0x0002
        blocchi[indice].u.ki.time = 0
        blocchi[indice].u.ki.dwExtraInfo = 0
    return user32.SendInput(2, ctypes.byref(blocchi), ctypes.sizeof(INPUT)) == 2


def _rettangolo_finestra(hwnd):
    import ctypes

    user32 = _user32()

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rettangolo = RECT()
    if not hwnd or not user32.GetWindowRect(hwnd, ctypes.byref(rettangolo)):
        return None
    return rettangolo


def _coord_sullo_schermo(x, y):
    """Vero se il punto cade su un monitor. Fuori schermo il clic non parte."""
    import ctypes

    user32 = _user32()
    if not getattr(_user32, "metriche_pronte", False):
        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int
        _user32.metriche_pronte = True
    origine_x = user32.GetSystemMetrics(76)
    origine_y = user32.GetSystemMetrics(77)
    larghezza = user32.GetSystemMetrics(78)
    altezza = user32.GetSystemMetrics(79)
    px = int(x)
    py = int(y)
    return origine_x <= px < origine_x + larghezza and origine_y <= py < origine_y + altezza


def _clicca_punto(x, y):
    """Clicca un punto e restituisce la posizione del cursore per ripristinarla."""
    import ctypes

    user32 = _user32()

    class PUNTO(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    prima = PUNTO()
    user32.GetCursorPos(ctypes.byref(prima))
    if not _coord_sullo_schermo(x, y):
        return (prima.x, prima.y)
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.08)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.12)
    return (prima.x, prima.y)


def _metti_whatsapp_cliccabile(hwnd):
    """La finestra resta invisibile. Il fuoco serve solo perché i tasti finiscano nella casella."""
    if not hwnd:
        return
    _rivela_whatsapp_nascosto()
    _porta_fuoco_whatsapp(hwnd)


def _attendi_casella_windows(hwnd, testo, secondi):
    """Vero solo se in basso c'è proprio questo messaggio, non quello rimasto prima.

    La copia parte da un testo di controllo: se gli appunti non cambiano, la casella
    non si legge e non si dà il messaggio per pronto.
    """
    global _y_casella_whatsapp

    _metti_whatsapp_cliccabile(hwnd)
    if _y_casella_whatsapp is not None:
        _clicca_casella_windows(hwnd)
        if _stessa_bozza(_leggi_casella_vera() or "", testo):
            return True
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return False
    larghezza = rettangolo.right - rettangolo.left
    altezza = rettangolo.bottom - rettangolo.top
    centro_x = rettangolo.left + larghezza / 2
    base = max(44.0, min(96.0, altezza * 0.085))
    distanze = [
        base, base - 8, base + 8, base - 16, base + 16,
        base - 24, base + 24, base - 34, base + 34,
    ]
    scadenza = time.time() + secondi
    posizione = None
    try:
        while time.time() < scadenza:
            for distanza in distanze:
                y = rettangolo.bottom - distanza
                if y <= rettangolo.top + 40:
                    continue
                posizione = _clicca_punto(centro_x, y)
                if _stessa_bozza(_leggi_casella_vera() or "", testo):
                    _y_casella_whatsapp = y
                    return True
                if time.time() >= scadenza:
                    break
            if not _pausa(0.35):
                return False
    finally:
        if posizione is not None:
            try:
                _user32().SetCursorPos(posizione[0], posizione[1])
            except Exception:
                pass
    return False


def _sonda_casella(hwnd, testo):
    """True se il messaggio è uscito, False se è ancora in casella, None se non si legge.

    Si scrive un segno in fondo. Se si rilegge solo quello, la casella era vuota.
    Se la copia non parte, non si conta come inviato: è il caso in cui il testo
    resta fermo e parte solo all'appuntamento successivo.
    """
    if not hwnd:
        return None
    _metti_whatsapp_cliccabile(hwnd)
    if not _whatsapp_ha_il_fuoco(hwnd):
        return None
    _clicca_casella_windows(hwnd)
    if not _whatsapp_ha_il_fuoco(hwnd):
        return None
    _premi_tasto_windows(0x23)
    if not _scrivi_unicode("§"):
        return None
    if not _pausa(0.12):
        return None
    letto = _leggi_casella_vera() or ""
    pulito = _normalizza_testo(letto)
    if not pulito.endswith("§"):
        return None
    quante = len(pulito) - len(pulito.rstrip("§"))
    _premi_tasto_windows(0x27)
    for _ in range(quante):
        _premi_tasto_windows(0x08)
    resto = pulito.rstrip("§").strip()
    if not resto:
        return True
    if _stessa_bozza(resto, testo) or _normalizza_testo(testo) in pulito:
        return False
    return None


def _attendi_invio_windows(testo, secondi, progresso=None, da=None, a=None):
    """Vero se gli appunti non sono più il messaggio: WhatsApp lo ha preso."""
    if not _pausa(0.45, progresso, da, da):
        return False
    inizio = time.time()
    while time.time() - inizio < secondi:
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(0.9, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        _copia_casella_windows()
        if not _pausa(0.15):
            return False
        copia = _appunti_windows() or ""
        if copia == _SENTINELLA_APPUNTI:
            if not _pausa(0.2):
                return False
            continue
        if copia and not _stessa_bozza(copia, testo):
            if progresso is not None and a is not None:
                progresso(a)
            return True
        if not _pausa(0.25):
            return False
    return False


def _clicca_casella_windows(hwnd):
    """Un clic al centro della casella in basso, così Invio finisce sul messaggio."""
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return False
    larghezza = rettangolo.right - rettangolo.left
    altezza = rettangolo.bottom - rettangolo.top
    x = rettangolo.left + larghezza / 2
    if _y_casella_whatsapp is not None:
        y = _y_casella_whatsapp
    else:
        y = rettangolo.bottom - max(48.0, min(90.0, altezza * 0.08))
    prima = _clicca_punto(x, y)
    try:
        return True
    finally:
        try:
            _user32().SetCursorPos(prima[0], prima[1])
        except Exception:
            pass


def _clicca_pulsante_invia_windows(hwnd):
    """Preme il pulsante che si chiama Invia, senza cliccare l'icona degli emoji."""
    del hwnd
    return bool(_clicca_invia_windows())


def _leggi_casella_vera():
    """Legge la casella. None se la copia non è partita e sono rimasti gli appunti di controllo."""
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    if not _copia_casella_windows():
        return None
    letto = _appunti_windows() or ""
    if letto == _SENTINELLA_APPUNTI:
        return None
    return letto


def _prepara_casella_verificata(hwnd, testo):
    """Il promemoria scrive il testo e controlla che sia proprio nella casella di WhatsApp."""
    from ctypes import wintypes

    user32 = _user32()
    user32.SetWindowPos(hwnd, wintypes.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    _porta_fuoco_whatsapp(hwnd)
    _clicca_casella_windows(hwnd)
    if _stessa_bozza(_leggi_casella_vera() or "", testo):
        return True
    _appunti_scrivi(testo)
    _premi_con_ctrl_windows(0x41)
    _premi_con_ctrl_windows(0x56)
    if not _pausa(0.35):
        return False
    return _stessa_bozza(_leggi_casella_vera() or "", testo)


def _casella_svuotata(hwnd, testo):
    """Vero solo se, dopo Invio, il messaggio non è più nella casella."""
    for _ in range(4):
        _clicca_casella_windows(hwnd)
        letto = _leggi_casella_vera()
        if letto is None:
            if not _pausa(0.35):
                return False
            continue
        return not _stessa_bozza(letto, testo)
    return False


def _invia_dagli_appunti_windows(hwnd, testo, progresso=None):
    """Invia da solo il testo già scritto. L'utente non preme Invio.

    Ctrl+Invio parte anche se «Invio per inviare» è spento.
    Invio e il pulsante Invia si usano solo se il testo è ancora nella casella.
    La barra sale insieme ai tentativi di WhatsApp.
    """
    originale = _appunti_windows()
    try:
        _rilascia_modificatori_windows()
        _porta_fuoco_whatsapp(hwnd)
        if _sta_registrando(hwnd):
            _annulla_registrazione(hwnd)
        _premi_con_ctrl_windows(0x0D)
        if not _pausa(0.45, progresso, 0.74, 0.9):
            return False
        letto = _leggi_casella_vera()
        if letto is not None and _stessa_bozza(letto, testo):
            _premi_tasto_windows(0x0D)
            if not _pausa(0.3, progresso, 0.9, 0.96):
                return False
        return True
    finally:
        _rilascia_tasti_windows(0x11, 0x0D, 0x27)
        _appunti_windows(originale)


def _attendi_bozza(secondi):
    """Vero solo quando il messaggio è nella casella in basso di WhatsApp."""
    inizio = time.time()
    while time.time() - inizio < secondi:
        testo = _testo_bozza()
        if testo.startswith("BOZZA:") and "10.5" in testo:
            return True
        if not _pausa(0.35):
            return False
    return False


def _bozza_andata(secondi):
    """Vero solo se la casella in basso si legge e il messaggio non è più lì."""
    inizio = time.time()
    while time.time() - inizio < secondi:
        testo = (_testo_bozza() or "").strip()
        if testo == "VUOTA":
            return True
        if not _pausa(0.35):
            return False
    return False


def _chiudi_whatsapp_mac():
    """Chiede a WhatsApp di uscire senza attivarlo."""
    _osascript(
        'if application "WhatsApp" is running then tell application "WhatsApp" to quit',
        timeout=5,
    )


def _invia_con_whatsapp_desktop_mac_corpo(numero, testo, progresso=None):
    global _progresso_attivo
    _progresso_attivo = progresso
    try:
        return _invia_con_whatsapp_desktop_mac_passi(numero, testo, progresso)
    finally:
        _progresso_attivo = None


def _invia_con_whatsapp_desktop_mac_passi(numero, testo, progresso=None):
    global _blocco_nascondi
    if progresso:
        progresso(0.08)
    _metti_app_dietro()
    _ricorda_chi_e_davanti()
    if not _apri_whatsapp_mac(numero, testo):
        return False
    if progresso:
        progresso(0.18)
    if _whatsapp_segnala_numero_errato_mac():
        return False
    aperto = _attendi_whatsapp_mac(8.0, progresso, 0.18, 0.5)
    if not aperto and not _whatsapp_in_esecuzione_mac():
        if not _apri_whatsapp_mac(numero, testo):
            return False
        aperto = _attendi_whatsapp_mac(6.0, progresso, 0.3, 0.5)
    if (not aperto and not _whatsapp_in_esecuzione_mac()) or _whatsapp_segnala_numero_errato_mac():
        return False
    if not _accesso_desktop_whatsapp_pronto():
        return False
    _blocco_nascondi = True
    try:
        _attiva_whatsapp_mac()
        if progresso:
            progresso(0.45)
        if not _apri_chat_con_testo_mac(numero, testo):
            _ripristina_campo_testo_vuoto()
            return False
        if not _invia_con_tasto_invio_mac(testo, progresso):
            _ripristina_campo_testo_vuoto()
            return False
        global _bozza_gia_scritta
        _bozza_gia_scritta = None
    finally:
        _blocco_nascondi = False
    if _whatsapp_segnala_numero_errato_mac():
        return False
    return True


def _browser_web_mac_disponibile():
    return any(
        os.path.isdir(percorso)
        for percorso in (
            "/Applications/Safari.app",
            "/Applications/Google Chrome.app",
            os.path.expanduser("~/Applications/Google Chrome.app"),
            "/Applications/Microsoft Edge.app",
            os.path.expanduser("~/Applications/Microsoft Edge.app"),
        )
    )


def _contesto_whatsapp_mac(gestore, visibile=False):
    """Apre WhatsApp Web con Chromium incluso o con un browser installato."""
    base = os.path.join(
        os.path.expanduser("~/Library/Application Support"),
        "10.5 Mario Ammirati",
        "whatsapp_session",
    )
    canali = [None] if getattr(sys, "frozen", False) else []
    for nome, cartella in (
        ("chrome", "/Applications/Google Chrome.app"),
        ("chrome", os.path.expanduser("~/Applications/Google Chrome.app")),
        ("msedge", "/Applications/Microsoft Edge.app"),
        ("msedge", os.path.expanduser("~/Applications/Microsoft Edge.app")),
    ):
        if os.path.isdir(cartella) and nome not in canali:
            canali.append(nome)
    argomenti = ["--disable-notifications"]
    if not visibile:
        argomenti.append("--disable-blink-features=AutomationControlled")
    ultimo = None
    for nome in canali:
        cartella = os.path.join(base, nome or "chromium")
        os.makedirs(cartella, exist_ok=True)
        try:
            return gestore.chromium.launch_persistent_context(
                user_data_dir=cartella,
                channel=nome,
                headless=not visibile,
                viewport={"width": 1100, "height": 800},
                user_agent=_agente_browser(),
                args=argomenti,
            )
        except Exception as errore:
            ultimo = errore
    if ultimo:
        raise ultimo
    raise RuntimeError("Chrome o Edge non trovato")


def _whatsapp_desktop_disponibile():
    """Vero se su questo computer è installato WhatsApp Desktop."""
    if sys.platform == "darwin":
        return any(
            os.path.isdir(percorso)
            for percorso in (
                "/Applications/WhatsApp.app",
                os.path.expanduser("~/Applications/WhatsApp.app"),
            )
        )
    if os.name != "nt":
        return False
    import winreg
    chiavi = (
        (winreg.HKEY_CURRENT_USER, r"Software\Classes\whatsapp"),
        (winreg.HKEY_CLASSES_ROOT, "whatsapp"),
    )
    for radice, percorso in chiavi:
        try:
            with winreg.OpenKey(radice, percorso):
                return True
        except OSError:
            continue
    percorsi = (
        os.path.expandvars(r"%LOCALAPPDATA%\WhatsApp\WhatsApp.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\WhatsApp\WhatsApp.Root.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\WhatsApp\WhatsApp.exe"),
    )
    if any(os.path.isfile(percorso) for percorso in percorsi):
        return True
    pacchetto = os.path.expandvars(r"%ProgramFiles%\WindowsApps")
    if os.path.isdir(pacchetto):
        try:
            return any(nome.lower().startswith("5319275a.whatsappdesktop") for nome in os.listdir(pacchetto))
        except OSError:
            return False
    return False


def _apri_url_whatsapp(base, numero, testo):
    from urllib.parse import quote
    # Il + va scritto come %2B: nel link di WhatsApp un + da solo diventa uno spazio.
    indirizzo = f"{base}?phone={numero}&text={quote(testo, safe='')}"
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        shell = ctypes.windll.shell32
        shell.ShellExecuteW.argtypes = [
            wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR,
            wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int,
        ]
        shell.ShellExecuteW.restype = ctypes.c_void_p
        # Mostra la finestra senza attivare la cornice ancora vuota. Il fuoco arriva sulla finestra vera.
        global _casella_pronta
        _casella_pronta = None
        esito = int(shell.ShellExecuteW(None, "open", indirizzo, None, None, 4) or 0)
        if esito <= 32:
            return False
        if _nascondi_whatsapp:
            for hwnd in list(_finestre_con_whatsapp()) + _finestre_pagina_whatsapp():
                _parcheggi_finestra_whatsapp(hwnd)
        return True
    url = QUrl.fromEncoded(indirizzo.encode("utf-8"))
    return QDesktopServices.openUrl(url)


def _prepara_spostamento_finestre():
    import ctypes
    from ctypes import wintypes

    user32 = _user32()
    if getattr(_user32, "fondo_pronto", False):
        return user32
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetWindowPlacement.restype = wintypes.BOOL
    user32.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.SetWindowPlacement.restype = wintypes.BOOL
    _user32.fondo_pronto = True
    return user32


def _classe_finestra(hwnd):
    if not hwnd:
        return ""
    user32 = _user32()
    if not getattr(_user32, "classe_pronta", False):
        user32.GetClassNameW.argtypes = [wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        _user32.classe_pronta = True
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def _e_webview_whatsapp(hwnd):
    """La pagina interna di WhatsApp. Se la si apre da sola resta una finestra bianca."""
    classe = _classe_finestra(hwnd).lower()
    return classe.startswith("chrome_widgetwin") or classe.startswith("chrome_")


def _prepara_vetro_finestre():
    """Prepara le chiamate per togliere la trasparenza che sbianca WhatsApp."""
    import ctypes
    from ctypes import wintypes

    user32 = _prepara_spostamento_finestre()
    if not getattr(_user32, "trasparenza_pronta", False):
        user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.GetWindowLongPtrW.restype = ctypes.c_void_p
        user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        _user32.trasparenza_pronta = True
    if not getattr(_user32, "mostra_pronto", False):
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.ShowWindow.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        _user32.mostra_pronto = True
    if not getattr(_user32, "ridisegno_pronto", False):
        user32.RedrawWindow.argtypes = [
            wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
        ]
        user32.RedrawWindow.restype = wintypes.BOOL
        _user32.ridisegno_pronto = True
    return user32


def _mantello_finestra(hwnd, nascosto):
    """Nasconde la finestra senza il vetro trasparente: quel vetro lascia la pagina bianca."""
    if not hwnd or os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    dwm = ctypes.windll.dwmapi
    if not getattr(_mantello_finestra, "pronto", False):
        dwm.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint,
        ]
        dwm.DwmSetWindowAttribute.restype = ctypes.c_long
        _mantello_finestra.pronto = True
    valore = ctypes.c_int(1 if nascosto else 0)
    dwm.DwmSetWindowAttribute(hwnd, 13, ctypes.byref(valore), ctypes.sizeof(valore))


def _togli_vetro(hwnd):
    """Toglie la trasparenza. Con quella attiva la pagina di WhatsApp resta bianca."""
    if not hwnd or os.name != "nt":
        return
    user32 = _prepara_vetro_finestre()
    stile = int(user32.GetWindowLongPtrW(hwnd, -20) or 0)
    if not (stile & 0x00080000):
        return
    user32.SetWindowLongPtrW(hwnd, -20, stile & ~0x00080000)
    user32.SetWindowPos(
        hwnd, 0, 0, 0, 0, 0,
        0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020,
    )


def _finestre_pagina_whatsapp():
    """La pagina disegnata da Chrome, quella che diventa bianca se resta da sola."""
    user32 = _user32()
    trovate = []

    def callback(hwnd, _lparam):
        if _e_webview_whatsapp(hwnd) and "whatsapp" in _titolo_finestra(hwnd).lower():
            trovate.append(hwnd)
        return True

    user32.EnumWindows(_user32.tipo_enum(callback), 0)
    return trovate


def _attendi_pagina_whatsapp(secondi=2.0):
    """Aspetta la chat. Prima di lei WhatsApp mostra solo la cornice bianca."""
    fine = time.time() + secondi
    while True:
        pagine = _finestre_pagina_whatsapp()
        if pagine:
            return pagine[0]
        if time.time() >= fine:
            return None
        time.sleep(0.05)


def _nascondi_finestra_whatsapp(hwnd, *, mantello=True):
    """Non rende più trasparente WhatsApp: quel vetro lascia la pagina bianca."""
    del hwnd, mantello
    return


def _mostra_finestra_whatsapp(hwnd):
    """Toglie solo il vetro, se era rimasto. Non ridisegna la pagina: resterebbe bianca."""
    _togli_vetro(hwnd)
    _mantello_finestra(hwnd, False)


def _sistema_pagina_davanti():
    """Toglie il vetro. La pagina interna non va davanti: da sola è lo schermo bianco."""
    for hwnd in _finestre_con_whatsapp():
        _togli_vetro(hwnd)
        _mantello_finestra(hwnd, False)
    for pagina in _finestre_pagina_whatsapp():
        _togli_vetro(pagina)
        _mantello_finestra(pagina, False)


def _parcheggi_finestra_whatsapp(hwnd):
    """Tiene WhatsApp invisibile, ma dove il programma può ancora scrivere e inviare."""
    from ctypes import wintypes

    if not _nascondi_whatsapp or not hwnd or os.name != "nt":
        return
    user32 = _prepara_vetro_finestre()
    if not user32.IsWindow(hwnd):
        return
    if not _e_webview_whatsapp(hwnd):
        _memorizza_posizione_whatsapp(hwnd)
    # La trasparenza mantiene la finestra invisibile mentre riceve i tasti.
    # Il mantello DWM ostacola il focus e la lettura della casella.
    _nascondi_finestra_whatsapp(hwnd, mantello=not _blocco_nascondi)
    rettangolo = _rettangolo_finestra(hwnd)
    fuori = (
        rettangolo is None
        or not _coord_sullo_schermo(rettangolo.left + 20, rettangolo.top + 20)
    )
    if fuori:
        sinistra, alto, destra, basso = _posizione_whatsapp_salvata or (80, 60, 1180, 860)
        if destra - sinistra < 800 or basso - alto < 560:
            sinistra, alto, destra, basso = 80, 60, 1180, 860
        user32.SetWindowPos(
            hwnd,
            wintypes.HWND(-2),
            sinistra,
            alto,
            destra - sinistra,
            basso - alto,
            0x0010 | 0x0004,
        )


def _sposta_whatsapp_fuori_schermo(hwnd, fuoco=False):
    """Tiene WhatsApp fuori dallo schermo per tutto l'invio."""
    del fuoco
    if not hwnd or os.name != "nt":
        return
    _parcheggi_finestra_whatsapp(hwnd)
    for pagina in _finestre_pagina_whatsapp():
        _parcheggi_finestra_whatsapp(pagina)


def _memorizza_posizione_whatsapp(hwnd):
    """Ricorda dove stava WhatsApp quando era ancora sullo schermo."""
    global _posizione_whatsapp_salvata
    if not hwnd:
        return
    if _user32().IsIconic(hwnd):
        return
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return
    larghezza = rettangolo.right - rettangolo.left
    altezza = rettangolo.bottom - rettangolo.top
    if larghezza < 400 or altezza < 300:
        return
    if not _coord_sullo_schermo(rettangolo.left + 20, rettangolo.top + 20):
        return
    _posizione_whatsapp_salvata = (
        rettangolo.left,
        rettangolo.top,
        rettangolo.right,
        rettangolo.bottom,
    )


def _finestre_con_whatsapp():
    """Tutte le finestre di WhatsApp, anche quelle finite fuori dallo schermo."""
    import ctypes

    user32 = _user32()
    trovate = []

    def callback(hwnd, _lparam):
        titolo = _titolo_finestra(hwnd).lower()
        if "whatsapp" in titolo and "gdi+" not in titolo and not _e_webview_whatsapp(hwnd):
            trovate.append(hwnd)
        return True

    user32.EnumWindows(_user32.tipo_enum(callback), 0)
    del ctypes
    return trovate


def _finestre_ui_whatsapp():
    """Cornice e pagina. La casella del messaggio sta nella pagina."""
    viste = []
    for hwnd in list(_finestre_con_whatsapp()) + _finestre_pagina_whatsapp():
        if hwnd not in viste:
            viste.append(hwnd)
    return viste


def _rivela_whatsapp_nascosto():
    """La finestra nascosta resta raggiungibile, senza comparire sullo schermo."""
    if os.name != "nt":
        return
    if not _nascondi_whatsapp:
        hwnd = _finestra_whatsapp()
        if hwnd and _finestra_fuori_schermo(hwnd):
            _riporta_whatsapp_sul_posto()
        elif hwnd:
            _rendi_finestra_whatsapp_visibile(hwnd)
        return
    user32 = _user32()
    for hwnd in _finestre_con_whatsapp():
        if not _nascondi_whatsapp and not user32.IsWindowVisible(hwnd):
            user32.ShowWindow(hwnd, 4)
        _sposta_whatsapp_fuori_schermo(hwnd, fuoco=False)


def _attiva_finestra(hwnd):
    """Porta una finestra davanti anche se l'invio gira in un filo secondario."""
    import ctypes
    from ctypes import wintypes

    if not hwnd or os.name != "nt":
        return False
    user32 = _user32()
    if not user32.IsWindowVisible(hwnd):
        user32.ShowWindow(hwnd, 9)
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    processo = wintypes.DWORD()
    thread_loro = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(processo))
    thread_nostro = kernel32.GetCurrentThreadId()
    davanti = user32.GetForegroundWindow()
    thread_davanti = user32.GetWindowThreadProcessId(davanti, ctypes.byref(processo)) if davanti else 0
    attaccati = []

    def attacca(origine, destinazione):
        if origine and destinazione and origine != destinazione:
            if user32.AttachThreadInput(origine, destinazione, True):
                attaccati.append((origine, destinazione))

    attacca(thread_nostro, thread_davanti)
    attacca(thread_nostro, thread_loro)
    try:
        user32.AllowSetForegroundWindow(0xFFFFFFFF)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
        if user32.GetForegroundWindow() != hwnd:
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 2, 0)
            user32.SetForegroundWindow(hwnd)
            user32.SetFocus(hwnd)
    finally:
        for origine, destinazione in attaccati:
            user32.AttachThreadInput(origine, destinazione, False)
    return user32.GetForegroundWindow() == hwnd


def _chiudi_finestre_whatsapp():
    """Chiude la finestra intera a invii finiti. La pagina da sola non si chiude: resterebbe bianca."""
    _chiudi_sessione_web()
    if sys.platform == "darwin":
        _chiudi_whatsapp_mac()
        return
    if os.name != "nt":
        return
    from ctypes import wintypes

    user32 = _user32()
    if not getattr(_user32, "chiudi_pronta", False):
        user32.PostMessageW.argtypes = [
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        ]
        user32.PostMessageW.restype = wintypes.BOOL
        _user32.chiudi_pronta = True
    cornici = [hwnd for hwnd in _finestre_con_whatsapp() if hwnd and user32.IsWindow(hwnd)]
    if not cornici:
        return
    for hwnd in cornici:
        if user32.IsWindow(hwnd):
            user32.PostMessageW(hwnd, 0x0112, 0xF060, 0)


def _termina_sessione_whatsapp_desktop():
    """L'ultimo messaggio è partito: si chiude WhatsApp una volta sola."""
    global _posizione_whatsapp_salvata, _bozza_gia_scritta, _casella_pronta, _casella_svuotata
    _posizione_whatsapp_salvata = None
    try:
        if not _casella_svuotata:
            if os.name == "nt" and (_finestre_con_whatsapp() or _whatsapp_sopra):
                _ripristina_campo_testo_vuoto(_whatsapp_sopra)
            elif sys.platform == "darwin" and _whatsapp_in_esecuzione_mac():
                _ripristina_campo_testo_vuoto()
        _bozza_gia_scritta = None
        _casella_pronta = None
        _chiudi_finestre_whatsapp()
    finally:
        _casella_svuotata = False
        _blocca_cambio_finestra(False)
        _torna_a_chi_cera_davanti()


def _tieni_whatsapp_nascosto():
    """Lascia WhatsApp fuori dallo schermo, senza attivarlo."""
    if os.name != "nt":
        return
    for hwnd in list(_finestre_con_whatsapp()) + _finestre_pagina_whatsapp():
        _parcheggi_finestra_whatsapp(hwnd)


def _processo_whatsapp_windows(hwnd):
    """Identifica WhatsApp Desktop dal suo eseguibile."""
    import ctypes
    from ctypes import wintypes

    user32 = _user32()
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    processo = kernel32.OpenProcess(0x1000, False, pid.value)
    if not processo:
        return False
    try:
        percorso = ctypes.create_unicode_buffer(32768)
        lunghezza = wintypes.DWORD(len(percorso))
        if not kernel32.QueryFullProcessImageNameW(processo, 0, percorso, ctypes.byref(lunghezza)):
            return False
        nome = os.path.basename(percorso.value).casefold()
        return nome in {"whatsapp.exe", "whatsapp.root.exe"}
    finally:
        kernel32.CloseHandle(processo)


def _porta_whatsapp_sopra(hwnd):
    """Tiene WhatsApp fuori dallo schermo. Lo mostra solo per l'accesso."""
    if _mostra_accesso:
        _mostra_whatsapp_sullo_schermo()
        return
    _sposta_whatsapp_fuori_schermo(hwnd, fuoco=False)


def _e_finestra_whatsapp(hwnd):
    titolo = _titolo_finestra(hwnd).lower()
    return "whatsapp" in titolo and "gdi+" not in titolo


def _rendi_finestra_whatsapp_visibile(hwnd):
    """Toglie il vetro, così si vede la chat e non la pagina bianca."""
    if not hwnd or os.name != "nt":
        return
    if _e_webview_whatsapp(hwnd):
        for principale in _finestre_con_whatsapp():
            _mostra_finestra_whatsapp(principale)
    _mostra_finestra_whatsapp(hwnd)
    for pagina in _finestre_pagina_whatsapp():
        _mostra_finestra_whatsapp(pagina)
    _sistema_pagina_davanti()


def _riporta_whatsapp_sul_posto():
    """Rimette WhatsApp dov'era, solo quando lo apri tu."""
    from ctypes import wintypes

    if os.name != "nt":
        return
    user32 = _prepara_vetro_finestre()
    sinistra, alto, destra, basso = _posizione_whatsapp_salvata or (80, 60, 1180, 860)
    larghezza = max(800, destra - sinistra)
    altezza = max(560, basso - alto)
    for hwnd in _finestre_con_whatsapp():
        _mostra_finestra_whatsapp(hwnd)
        user32.SetWindowPos(
            hwnd,
            wintypes.HWND(-2),
            sinistra,
            alto,
            larghezza,
            altezza,
            0x0040,
        )
    _sistema_pagina_davanti()


def mostra_whatsapp_se_lo_apre_lui():
    """Se apri WhatsApp tu, la finestra torna visibile. Durante l'invio resta nascosta."""
    if _invio_whatsapp_in_corso() or time.time() < _nascosto_fino:
        return
    if os.name == "nt":
        user32 = _user32()
        hwnd = user32.GetForegroundWindow()
        if hwnd and _e_finestra_whatsapp(hwnd):
            _riporta_whatsapp_sul_posto()
        return
    if sys.platform == "darwin" and _e_whatsapp_mac(_app_davanti_mac()):
        _osascript(
            """
tell application "System Events"
    if exists process "WhatsApp" then
        tell process "WhatsApp"
            set visible to true
            if (count of windows) > 0 then
                set position of window 1 to {80, 60}
                set size of window 1 to {1100, 800}
            end if
        end tell
    end if
end tell
""",
            timeout=3,
        )


def _ricorda_chi_e_davanti():
    """Ricorda il programma che l'utente sta usando, prima che parta l'invio."""
    global _finestra_da_ripristinare, _app_da_ripristinare_mac
    if os.name == "nt" and not _finestra_da_ripristinare:
        hwnd = _user32().GetForegroundWindow()
        if hwnd and not _e_finestra_whatsapp(hwnd):
            _finestra_da_ripristinare = hwnd
    if sys.platform == "darwin" and not _app_da_ripristinare_mac:
        nome = _app_davanti_mac()
        if nome and not _e_whatsapp_mac(nome):
            _app_da_ripristinare_mac = nome


def _restituisci_primo_piano():
    """Se WhatsApp ha preso il fuoco, lo rende al programma che c'era prima."""
    if os.name != "nt" or not _finestra_da_ripristinare:
        return
    user32 = _user32()
    attivo = user32.GetForegroundWindow()
    if not attivo or not _e_finestra_whatsapp(attivo):
        return
    if user32.IsWindow(_finestra_da_ripristinare):
        _blocca_cambio_finestra(False)
        user32.SetForegroundWindow(_finestra_da_ripristinare)
        if _nascondi_whatsapp:
            _blocca_cambio_finestra(True)


def _torna_a_chi_cera_davanti():
    """Ripristina la finestra precedente dopo la chiusura di WhatsApp."""
    global _finestra_da_ripristinare, _app_da_ripristinare_mac
    if os.name == "nt" and _finestra_da_ripristinare:
        user32 = _prepara_spostamento_finestre()
        hwnd = _finestra_da_ripristinare
        _finestra_da_ripristinare = None
        attiva = user32.GetForegroundWindow()
        if (not attiva or _e_finestra_whatsapp(attiva)) and user32.IsWindow(hwnd):
            # Alza la finestra senza attivarla, lasciando a Windows la gestione del focus.
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    if sys.platform == "darwin" and _app_da_ripristinare_mac:
        nome = _app_da_ripristinare_mac.replace("\\", "\\\\").replace('"', '\\"')
        _app_da_ripristinare_mac = None
        _osascript('tell application "{nome}" to activate'.format(nome=nome), timeout=3)


def _ciclo_whatsapp_nascosto():
    if os.name == "nt":
        _ciclo_nascondi_windows()
        return
    while _nascondi_whatsapp:
        if _mostra_accesso:
            time.sleep(0.05)
            continue
        try:
            if sys.platform == "darwin":
                _nascondi_finestre_mac()
        except Exception:
            pass
        time.sleep(0.2)


def _ciclo_nascondi_windows():
    """Tiene WhatsApp fuori dallo schermo per tutto l'invio e appena dopo."""
    while _nascondi_whatsapp or time.time() < _nascosto_fino:
        if _mostra_accesso:
            time.sleep(0.05)
            continue
        try:
            for hwnd in list(_finestre_con_whatsapp()) + _finestre_pagina_whatsapp():
                _parcheggi_finestra_whatsapp(hwnd)
        except Exception:
            pass
        time.sleep(0.005)


def _finestra_fuori_schermo(hwnd):
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return False
    return not _coord_sullo_schermo(rettangolo.left + 20, rettangolo.top + 20)


def _ciclo_riapertura_whatsapp():
    """Se dopo l'invio apri WhatsApp tu, lo rimette al suo posto."""
    while True:
        time.sleep(0.25)
        if _nascondi_whatsapp:
            continue
        try:
            mostra_whatsapp_se_lo_apre_lui()
        except Exception:
            pass


def _avvia_sorveglianza_riapertura():
    global _thread_riapertura
    if _thread_riapertura is not None and _thread_riapertura.is_alive():
        return
    import threading

    _thread_riapertura = threading.Thread(target=_ciclo_riapertura_whatsapp, daemon=True)
    _thread_riapertura.start()


def _avvia_whatsapp_nascosto():
    """Durante l'invio WhatsApp resta visibile, con la chat davanti alla cornice vuota."""
    global _nascondi_whatsapp, _nascosto_fino
    _nascondi_whatsapp = False
    _nascosto_fino = 0
    _blocca_cambio_finestra(False)
    if os.name != "nt":
        return
    user32 = _prepara_vetro_finestre()
    for hwnd in _finestre_con_whatsapp():
        _mostra_finestra_whatsapp(hwnd)
        user32.ShowWindow(hwnd, 9 if user32.IsIconic(hwnd) else 5)
    _sistema_pagina_davanti()
    cornici = _finestre_con_whatsapp()
    if cornici:
        user32.SetForegroundWindow(cornici[0])


def _ferma_whatsapp_nascosto():
    global _nascondi_whatsapp, _nascosto_fino
    _nascondi_whatsapp = False
    _nascosto_fino = time.time() + 2.0
    if _thread_nascondi is None or not _thread_nascondi.is_alive():
        return
    fine = time.time() + 0.2
    while _thread_nascondi.is_alive() and time.time() < fine:
        _attesa_invio(0.02)


def _blocca_cambio_finestra(blocca):
    """Impedisce a WhatsApp di portarsi davanti durante l'invio."""
    if os.name != "nt":
        return
    from ctypes import wintypes

    user32 = _user32()
    if not getattr(_user32, "blocco_pronto", False):
        user32.LockSetForegroundWindow.argtypes = [wintypes.UINT]
        user32.LockSetForegroundWindow.restype = wintypes.BOOL
        _user32.blocco_pronto = True
    user32.LockSetForegroundWindow(1 if blocca else 2)


def _chiudi_whatsapp_windows(hwnd):
    """Chiude la sessione desktop di invio."""
    del hwnd
    _termina_sessione_whatsapp_desktop()


def _lascia_partire_messaggio(hwnd, prima_volta=False):
    """Dopo Invio WhatsApp spedisce solo se la finestra è normale, anche se sta dietro.

    Se resta quasi invisibile, il testo esce dalla casella ma il messaggio parte
    solo quando l'appuntamento successivo riattiva WhatsApp.
    Al primo invio della sessione (o a WhatsApp appena avviato) serve più tempo.
    """
    from ctypes import wintypes

    if not hwnd or os.name != "nt":
        return
    user32 = _prepara_spostamento_finestre()
    # Resta nascosto: mostrarlo fa comparire la finestra prima che l'invio sia finito.
    _nascondi_finestra_whatsapp(hwnd)
    for pagina in _finestre_pagina_whatsapp():
        _nascondi_finestra_whatsapp(pagina)
    user32.SetWindowPos(hwnd, wintypes.HWND(1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    # Porta avanti le finestre dell'applicazione senza toccare WhatsApp.
    finestre_nostre = _nostre_finestre_windows()
    for nostra in finestre_nostre:
        user32.SetWindowPos(nostra, wintypes.HWND(0), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    attesa = 6.0 if prima_volta else 3.0
    _pausa(attesa)

def _incolla_nel_punto(hwnd, x, y, testo):
    """Mette il messaggio in quel punto della casella, al posto di quello che c'era."""
    _porta_fuoco_whatsapp(hwnd)
    _clicca_punto(x, y)
    _appunti_scrivi(testo)
    _premi_con_ctrl_windows(0x41)
    _premi_con_ctrl_windows(0x56)
    if not _pausa(0.25):
        return False
    if _stessa_bozza(_leggi_casella_vera() or "", testo):
        return True
    return False


def _incolla_messaggio_in_casella(hwnd, numero, testo, progresso, secondi):
    """Apre la chat e incolla il testo. Invio parte solo dopo, quando il testo c'è."""
    global _y_casella_whatsapp

    originale = _appunti_windows()
    inizio = time.time()
    ultimo_link = 0.0
    try:
        while time.time() - inizio < secondi:
            if progresso is not None and secondi > 0:
                fatto = min(0.95, (time.time() - inizio) / secondi)
                progresso(0.5 + 0.12 * fatto)
            if time.time() - ultimo_link >= 2.2:
                _rivela_whatsapp_nascosto()
                _metti_whatsapp_cliccabile(hwnd)
                if not _apri_url_whatsapp("whatsapp://send", numero, ""):
                    return False
                ultimo_link = time.time()
                if not _pausa(0.7):
                    return False
            rettangolo = _rettangolo_finestra(hwnd)
            if rettangolo is None:
                if not _pausa(0.3):
                    return False
                continue
            larghezza = rettangolo.right - rettangolo.left
            altezza = rettangolo.bottom - rettangolo.top
            x = rettangolo.left + larghezza / 2
            base = max(44.0, min(96.0, altezza * 0.085))
            distanze = [base, base - 10, base + 10, base - 22, base + 22, base - 34]
            ys = []
            if _y_casella_whatsapp is not None:
                ys.append(_y_casella_whatsapp)
            for distanza in distanze:
                y = rettangolo.bottom - distanza
                if y > rettangolo.top + 40:
                    ys.append(y)
            for y in ys:
                if _incolla_nel_punto(hwnd, x, y, testo):
                    _y_casella_whatsapp = y
                    if progresso is not None:
                        progresso(0.62)
                    return True
                if time.time() >= inizio + secondi:
                    break
            if not _pausa(0.3):
                return False
        return False
    finally:
        _appunti_scrivi(originale or "")


def _messaggio_pronto_in_casella(hwnd, numero, testo, progresso, secondi):
    """Aspetta che in basso ci sia questo messaggio. Solo allora si può premere Invio.

    Se parte il link e subito dopo Invio, WhatsApp scrive il testo troppo tardi:
    l'appuntamento risulta salvato e il messaggio esce solo all'operazione dopo.
    """
    inizio = time.time()
    ultimo_link = inizio
    while time.time() - inizio < secondi:
        if progresso is not None and secondi > 0:
            fatto = min(0.95, (time.time() - inizio) / secondi)
            progresso(0.5 + 0.12 * fatto)
        if _attendi_casella_windows(hwnd, testo, 1.8):
            if progresso is not None:
                progresso(0.62)
            return True
        if time.time() - ultimo_link >= 1.6:
            _rivela_whatsapp_nascosto()
            _metti_whatsapp_cliccabile(hwnd)
            if not _apri_url_whatsapp("whatsapp://send", numero, testo):
                return False
            ultimo_link = time.time()
        if not _pausa(0.3):
            return False
    return False


def _foto_fondo_subito(hwnd):
    """Foto della finestra. Il pulsante verde sta in basso a destra."""
    import ctypes
    from ctypes import wintypes

    if not hwnd or os.name != "nt":
        return None
    user32 = _user32()
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.c_uint]
    user32.PrintWindow.restype = wintypes.BOOL
    gdi = ctypes.windll.gdi32
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return None
    larghezza = int(rettangolo.right - rettangolo.left)
    altezza = int(rettangolo.bottom - rettangolo.top)
    if larghezza < 200 or altezza < 200:
        return None
    hdc = user32.GetDC(hwnd)
    memoria = gdi.CreateCompatibleDC(hdc)
    info = ctypes.create_string_buffer(40)
    ctypes.memset(info, 0, 40)
    ctypes.cast(info, ctypes.POINTER(ctypes.c_uint32))[0] = 40
    ctypes.cast(info, ctypes.POINTER(ctypes.c_int32))[1] = larghezza
    ctypes.cast(info, ctypes.POINTER(ctypes.c_int32))[2] = -altezza
    ctypes.cast(info, ctypes.POINTER(ctypes.c_uint16))[6] = 1
    ctypes.cast(info, ctypes.POINTER(ctypes.c_uint16))[7] = 32
    pixel = ctypes.c_void_p()
    bitmap = gdi.CreateDIBSection(memoria, info, 0, ctypes.byref(pixel), None, 0)
    precedente = gdi.SelectObject(memoria, bitmap)
    try:
        if not user32.PrintWindow(hwnd, memoria, 2) or not pixel.value:
            return None
        buffer = ctypes.string_at(pixel, larghezza * altezza * 4)
    finally:
        gdi.SelectObject(memoria, precedente)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memoria)
        user32.ReleaseDC(hwnd, hdc)
    return rettangolo, larghezza, altezza, 0, buffer


def _foto_fondo(hwnd):
    """Mentre esce la fascia in basso, la barra segue il tempo vero."""
    import threading

    esito = {}

    def lavoro():
        try:
            esito["foto"] = _foto_fondo_subito(hwnd)
        except Exception:
            esito["foto"] = None

    filo = threading.Thread(target=lavoro, daemon=True)
    filo.start()
    inizio = time.time()
    while filo.is_alive() and time.time() - inizio < 8:
        _attesa_invio(0.05)
    filo.join(0.3)
    return esito.get("foto")


def _analisi_fondo(hwnd):
    """Una foto sola: pulsante verde e registrazione, riusata se appena scattata."""
    global _fondo_cache, _stato_casella

    ora = time.time()
    if (
        _fondo_cache is not None
        and _fondo_cache[0] == hwnd
        and ora - _fondo_cache[1] < 0.35
    ):
        _stato_casella = _fondo_cache[2]["stato"]
        return _fondo_cache[2]
    _stato_casella = "sconosciuta"
    foto = _foto_fondo(hwnd)
    if not foto:
        return None
    rettangolo, larghezza, altezza, y0, buffer = foto

    def pixel(x, y):
        if y < y0 or y >= altezza or x < 0 or x >= larghezza:
            return 0, 0, 0
        i = ((y - y0) * larghezza + x) * 4
        return buffer[i], buffer[i + 1], buffer[i + 2]

    x1 = int(larghezza * 0.90)
    x2 = int(larghezza * 0.97)
    y1 = int(altezza * 0.88)
    y2 = int(altezza * 0.97)
    xs = []
    ys = []
    for y in range(y1, y2):
        for x in range(x1, x2):
            blu, verde, rosso = pixel(x, y)
            if verde > 150 and verde > rosso + 40 and verde > blu + 20:
                xs.append(x)
                ys.append(y)
    if len(xs) < 200:
        stato = "vuota"
        punto = None
    else:
        stato = "bozza"
        punto = (
            rettangolo.left + sum(xs) // len(xs),
            rettangolo.top + sum(ys) // len(ys),
        )
    rossi = 0
    for y in range(int(altezza * 0.91), int(altezza * 0.97)):
        for x in range(int(larghezza * 0.42), int(larghezza * 0.58)):
            blu, verde, rosso = pixel(x, y)
            if rosso > 180 and rosso > verde + 40 and rosso > blu + 40:
                rossi += 1
    esito = {"stato": stato, "punto": punto, "registra": rossi > 80}
    _stato_casella = stato
    _fondo_cache = (hwnd, time.time(), esito)
    return esito


def _punto_invio_verde(hwnd):
    """Centro del pulsante verde, solo quando c'è un testo da inviare."""
    global _stato_casella

    if not hwnd:
        _stato_casella = "sconosciuta"
        return None
    esito = _analisi_fondo(hwnd)
    if not esito:
        _stato_casella = "sconosciuta"
        return None
    return esito["punto"]


def _clicca_breve(x, y):
    """Un clic secco. Tenere premuto il microfono avvia un vocale."""
    import ctypes

    user32 = _user32()

    class PUNTO(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    prima = PUNTO()
    user32.GetCursorPos(ctypes.byref(prima))
    if not _coord_sullo_schermo(x, y):
        return
    global _blocco_nascondi
    prima = _blocco_nascondi
    _blocco_nascondi = True
    try:
        user32.SetCursorPos(int(x), int(y))
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        user32.mouse_event(0x0004, 0, 0, 0, 0)
    finally:
        _blocco_nascondi = prima
        try:
            user32.SetCursorPos(prima.x, prima.y)
        except Exception:
            pass


def _sta_registrando(hwnd):
    """Vero se in basso c'è il pallino rosso della registrazione vocale."""
    if not hwnd or os.name != "nt":
        return False
    esito = _analisi_fondo(hwnd)
    return bool(esito and esito["registra"])


def _annulla_registrazione(hwnd):
    """Butta via il vocale con Esc, senza cliccare il microfono né il tasto di invio."""
    global _fondo_cache
    if not hwnd:
        return
    _fondo_cache = None
    _porta_fuoco_whatsapp(hwnd)
    _premi_tasto_windows(0x1B)
    _attesa_invio(0.25)


def _aspetta_pulsante_verde(hwnd, secondi):
    scadenza = time.time() + secondi
    while time.time() < scadenza:
        if _sta_registrando(hwnd):
            _annulla_registrazione(hwnd)
        punto = _punto_invio_verde(hwnd)
        if punto:
            return punto
        if not _pausa(0.3):
            return None
    return None


def _svuota_casella(hwnd):
    """Toglie il testo rimasto, così il messaggio nuovo non si attacca a quello prima."""
    if not hwnd or _punto_invio_verde(hwnd) is None:
        return
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return
    larghezza = rettangolo.right - rettangolo.left
    altezza = rettangolo.bottom - rettangolo.top
    _porta_fuoco_whatsapp(hwnd)
    _clicca_breve(
        rettangolo.left + int(larghezza * 0.55),
        rettangolo.top + int(altezza * 0.93),
    )
    _premi_con_ctrl_windows(0x41)
    _premi_tasto_windows(0x2E)
    _pausa(0.3)


def _trova_casella_messaggio(auto, uia):
    """La casella in basso. Col testo dentro il nome non è più «Digita un messaggio»."""
    cond = auto.CreatePropertyCondition(
        uia.UIA_ControlTypePropertyId, uia.UIA_EditControlTypeId,
    )
    nominata = None
    scelto = None
    fondo = -1
    for hwnd in _finestre_ui_whatsapp():
        try:
            win = auto.ElementFromHandle(int(hwnd))
            lista = win.FindAll(uia.TreeScope_Descendants, cond)
        except Exception:
            continue
        _, alto, _, basso = _area_finestra_automazione(hwnd, win)
        limite = alto + (basso - alto) * 0.55
        for indice in range(int(lista.Length)):
            el = lista.GetElement(indice)
            try:
                nome = el.CurrentName or ""
            except Exception:
                nome = ""
            if nome.startswith("Digita un messaggio") or nome.startswith("Type a message"):
                nominata = el
            sinistra, alto_el, destra, fondo_el = _area_elemento(el)
            larghezza = destra - sinistra
            altezza = fondo_el - alto_el
            if larghezza < 160 or altezza < 18 or altezza > 520:
                continue
            if fondo_el < limite or fondo_el < fondo:
                continue
            fondo = fondo_el
            scelto = el
    return nominata or scelto


def _elemento_campo_basso(auto, uia):
    """Il campo modificabile più in basso: la casella del messaggio."""
    c1 = auto.CreatePropertyCondition(
        uia.UIA_ControlTypePropertyId, uia.UIA_EditControlTypeId,
    )
    c2 = auto.CreatePropertyCondition(
        uia.UIA_ControlTypePropertyId, uia.UIA_DocumentControlTypeId,
    )
    cond = auto.CreateOrCondition(c1, c2)
    scelto = None
    fondo = -1
    for hwnd in _finestre_ui_whatsapp():
        try:
            win = auto.ElementFromHandle(int(hwnd))
            lista = win.FindAll(uia.TreeScope_Descendants, cond)
        except Exception:
            continue
        _, alto, _, basso = _area_finestra_automazione(hwnd, win)
        limite = alto + (basso - alto) * 0.55
        for indice in range(int(lista.Length)):
            el = lista.GetElement(indice)
            sinistra, alto_el, destra, fondo_el = _area_elemento(el)
            larghezza = destra - sinistra
            altezza = fondo_el - alto_el
            if larghezza < 160 or altezza < 18 or altezza > 520:
                continue
            if fondo_el < limite or fondo_el < fondo:
                continue
            if _valore_elemento(el, uia) is None:
                continue
            fondo = fondo_el
            scelto = el
    return scelto


def _bozza_da_elemento(el, uia):
    """Testo della casella già trovata. None se il campo non è più quello."""
    testo = _valore_elemento(el, uia)
    if testo is None:
        return None
    if not str(testo).strip():
        return "VUOTA"
    return "BOZZA:" + str(testo)


def _leggi_bozza_whatsapp():
    """Testo nella casella. «BOZZA:...» se c'è un messaggio, «VUOTA» se la casella è vuota."""
    def calcolo(auto, uia):
        global _casella_pronta
        el = _casella_pronta
        if el is not None:
            letto = _bozza_da_elemento(el, uia)
            if letto is not None:
                return letto
            _casella_pronta = None
        el = _trova_casella_messaggio(auto, uia)
        if el is None:
            return ""
        letto = _bozza_da_elemento(el, uia)
        if letto is None:
            return ""
        _casella_pronta = el
        return letto

    try:
        return _sul_filo_automazione(calcolo) or ""
    except Exception:
        return ""


def _fuoco_casella_automazione(marcatore=None, *, esatto=False):
    """Mette il cursore nella casella senza portare la finestra davanti."""
    def calcolo(auto, uia):
        el = _trova_casella_messaggio(auto, uia)
        if el is None:
            return False
        try:
            if marcatore:
                valore = _valore_elemento(el, uia) or ""
                if esatto:
                    if not _bozza_contiene_messaggio("BOZZA:" + valore, marcatore):
                        return False
                elif marcatore not in valore:
                    return False
            el.SetFocus()
            if marcatore:
                return bool(el.CurrentHasKeyboardFocus)
        except Exception:
            return False
        return True

    return bool(_sul_filo_automazione(calcolo))


def _bozza_contiene_messaggio(bozza, testo):
    """Vero se in casella c'è solo questo messaggio, anche se le righe sono unite."""
    if not str(bozza or "").startswith("BOZZA:"):
        return False
    letto = " ".join(_normalizza_testo(bozza[6:]).split())
    atteso = " ".join(_normalizza_testo(testo).split())
    return bool(atteso) and letto == atteso


def _aspetta_testo_in_casella(hwnd, secondi, testo=""):
    """Vero appena in casella c'è questo messaggio. Non aspetta il disegno della chat."""
    del hwnd
    _fase_invio("pulsante")
    fine = time.time() + secondi
    while time.time() < fine:
        bozza = _leggi_bozza_whatsapp()
        if testo and _bozza_contiene_messaggio(bozza, testo):
            return True
        if not testo and str(bozza).startswith("BOZZA:"):
            return True
        if time.time() >= fine:
            return False
        _attesa_invio(0.05)
    return False


def _svuota_bozza_con_tastiera(hwnd):
    """Toglie il testo già presente. True solo se la casella risulta vuota."""
    if not hwnd:
        return False
    _punto_invio_verde(hwnd)
    if _stato_casella == "vuota":
        return True
    if _stato_casella != "bozza":
        return False
    if not _porta_fuoco_whatsapp(hwnd):
        return False
    _fuoco_casella_testo(hwnd)
    _attesa_invio(0.2)
    _premi_con_ctrl_windows(0x41)
    _premi_tasto_windows(0x2E)
    _attesa_invio(0.25)
    _punto_invio_verde(hwnd)
    return _stato_casella == "vuota"


def _svuota_bozza_letta(hwnd):
    """Toglie il testo già in casella anche se il pulsante verde non si vede."""
    if _leggi_bozza_whatsapp() == "VUOTA":
        return True
    for _ in range(4):
        if not _fuoco_casella_automazione() and not _porta_fuoco_whatsapp(hwnd):
            break
        _premi_con_ctrl_windows(0x41)
        _premi_tasto_windows(0x2E)
        _attesa_invio(0.2)
        if _leggi_bozza_whatsapp() == "VUOTA":
            return True
    if _leggi_bozza_whatsapp() == "VUOTA":
        return True
    return _svuota_bozza_con_tastiera(hwnd) or not _leggi_bozza_whatsapp().startswith("BOZZA:")


def _bozza_nostra_ancora_presente():
    """Vero se nella casella c'è ancora un messaggio del salone, non un testo scritto a mano."""
    letto = str(_leggi_bozza_whatsapp() or "")
    if letto.startswith("BOZZA:") and "10.5" in letto:
        return True
    if letto == "VUOTA":
        return False
    altro = str(_testo_bozza() or "")
    return altro.startswith("BOZZA:") and "10.5" in altro


def _svuota_valore_casella():
    """Toglie la bozza del salone dal campo. True se il campo non la contiene più."""
    def calcolo(auto, uia):
        el = _trova_casella_messaggio(auto, uia) or _elemento_campo_basso(auto, uia)
        if el is None:
            return "assente"
        valore = str(_valore_elemento(el, uia) or "")
        if "10.5" not in valore:
            return "vuoto"
        for codice, interfaccia in (
            (uia.UIA_ValuePatternId, uia.IUIAutomationValuePattern),
            (uia.UIA_LegacyIAccessiblePatternId, uia.IUIAutomationLegacyIAccessiblePattern),
        ):
            try:
                grezzo = el.GetCurrentPattern(codice)
                if not grezzo:
                    continue
                pattern = grezzo.QueryInterface(interfaccia)
                if codice == uia.UIA_ValuePatternId and pattern.CurrentIsReadOnly:
                    continue
                pattern.SetValue("")
                dopo = str(_valore_elemento(el, uia) or "")
                if "10.5" not in dopo:
                    return "vuoto"
            except Exception:
                continue
        try:
            el.SetFocus()
            if el.CurrentHasKeyboardFocus:
                return "tastiera"
        except Exception:
            return "no"
        return "no"

    esito = _sul_filo_automazione(calcolo)
    if esito == "tastiera":
        _premi_con_ctrl_windows(0x41)
        _premi_tasto_windows(0x2E)
        _attesa_invio(0.2)
        return not _bozza_nostra_ancora_presente()
    return esito in ("vuoto", "assente")


def _ripristina_campo_testo_vuoto(hwnd=None):
    """Dopo un invio interrotto il campo torna vuoto, così il messaggio nuovo entra da solo."""
    global _bozza_gia_scritta
    if sys.platform == "darwin":
        testo = str(_testo_bozza() or "")
        if not (testo.startswith("BOZZA:") and "10.5" in testo):
            return True
        vuoto = bool(_svuota_bozza_mac())
        if vuoto:
            _bozza_gia_scritta = None
        return vuoto
    if os.name != "nt":
        return True
    if not _bozza_nostra_ancora_presente():
        return True
    if hwnd is None:
        hwnd = _whatsapp_sopra or _finestra_whatsapp()
    for _ in range(3):
        if _svuota_valore_casella() and not _bozza_nostra_ancora_presente():
            _bozza_gia_scritta = None
            _attesa_invio(0.25)
            return True
        if hwnd:
            _svuota_bozza_letta(hwnd)
        if not _bozza_nostra_ancora_presente():
            _bozza_gia_scritta = None
            _attesa_invio(0.25)
            return True
        _attesa_invio(0.15)
    return not _bozza_nostra_ancora_presente()


def _copia_casella_rapida(hwnd):
    """Copia la casella. None se la copia non parte, testo vuoto se la casella è vuota."""
    if os.name != "nt" or not hwnd:
        return None
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        return None
    originale = _appunti_windows()
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    try:
        _fuoco_casella_testo(hwnd)
        _premi_con_ctrl_windows(0x41)
        _premi_con_ctrl_windows(0x43)
        copia = _SENTINELLA_APPUNTI
        for _ in range(4):
            time.sleep(0.03)
            copia = _appunti_windows() or ""
            if copia != _SENTINELLA_APPUNTI:
                break
        if copia == _SENTINELLA_APPUNTI:
            return None
        return copia
    finally:
        _appunti_scrivi(originale or "")


def _aspetta_testo_copiato(hwnd, testo, secondi):
    """Vero appena la copia della casella è questo messaggio, senza leggere tutta la finestra."""
    fine = time.time() + secondi
    while time.time() < fine:
        copia = _copia_casella_rapida(hwnd)
        if copia and _stessa_bozza(copia, testo):
            return True
        if copia and "10.5" in copia and not _stessa_bozza(copia, testo):
            return False
        if time.time() >= fine:
            return False
        _attesa_invio(0.04)
    return False


def _apri_chat_con_testo(hwnd, numero, testo, link_gia_aperto=False):
    """Apre la chat, poi attende il testo precompilato."""
    global _bozza_gia_scritta
    _bozza_gia_scritta = None
    if link_gia_aperto and testo and _aspetta_testo_copiato(hwnd, testo, 0.7):
        _bozza_gia_scritta = (numero, testo)
        return True
    bozza = _leggi_bozza_whatsapp()
    if testo and _bozza_contiene_messaggio(bozza, testo):
        _bozza_gia_scritta = (numero, testo)
        return True
    if (
        str(bozza).startswith("BOZZA:")
        and "10.5" in bozza
        and not _bozza_contiene_messaggio(bozza, testo)
    ):
        if not _ripristina_campo_testo_vuoto(hwnd):
            return False
        link_gia_aperto = False
    if not link_gia_aperto and not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    _fase_invio("scrittura")
    if _aspetta_testo_in_casella(hwnd, 5.0, testo):
        _bozza_gia_scritta = (numero, testo)
        return True
    bozza = _leggi_bozza_whatsapp()
    if (
        str(bozza).startswith("BOZZA:")
        and "10.5" in bozza
        and not _bozza_contiene_messaggio(bozza, testo)
    ):
        if not _ripristina_campo_testo_vuoto(hwnd):
            return False
        if not _apri_url_whatsapp("whatsapp://send", numero, testo):
            return False
        if _aspetta_testo_in_casella(hwnd, 3.0, testo):
            _bozza_gia_scritta = (numero, testo)
            return True
    # Un avvio a freddo può aprire la finestra senza applicare il link.
    # Riapri la chat solo prima di qualunque comando di invio.
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        return False
    if not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    if _aspetta_testo_in_casella(hwnd, 2.0, testo):
        _bozza_gia_scritta = (numero, testo)
        return True
    if not _sostituisci_bozza_desktop(hwnd, numero, testo):
        return False
    _bozza_gia_scritta = (numero, testo)
    return True


def _sostituisci_bozza_desktop(hwnd, numero, testo):
    """Sostituisce la bozza solo quando la casella ha ricevuto il link corrente."""
    from uuid import uuid4

    marcatore = f"Verifica WhatsApp {uuid4().hex}"
    if not _apri_url_whatsapp("whatsapp://send", numero, marcatore):
        return False

    scadenza = time.monotonic() + 2.0
    while time.monotonic() < scadenza:
        if _sta_registrando(hwnd):
            return False
        if _whatsapp_ha_il_fuoco(hwnd) and _fuoco_casella_automazione(marcatore):
            break
        _attesa_invio(0.1)
    else:
        _rimuovi_bozza_desktop(hwnd, marcatore)
        return False

    originale = _appunti_windows()
    pronta = False
    try:
        _appunti_scrivi(testo)
        if _appunti_windows() != testo or not _whatsapp_ha_il_fuoco(hwnd):
            return False
        # Incolla sulla selezione per sostituire tutto il contenuto della casella.
        _premi_con_ctrl_windows(0x41)
        if not _whatsapp_ha_il_fuoco(hwnd):
            return False
        _premi_con_ctrl_windows(0x56)
        pronta = _aspetta_testo_in_casella(hwnd, 2.0, testo)
        return pronta
    finally:
        _appunti_scrivi(originale or "")
        if not pronta:
            _rimuovi_bozza_desktop(hwnd, marcatore)
            _rimuovi_bozza_desktop(hwnd, testo)


def _rimuovi_bozza_desktop(hwnd, testo):
    """Svuota la casella solo se contiene ancora la bozza di questo invio."""
    if not _whatsapp_ha_il_fuoco(hwnd) or _sta_registrando(hwnd):
        return
    if not _fuoco_casella_automazione(testo, esatto=True):
        return
    if not _whatsapp_ha_il_fuoco(hwnd):
        return
    try:
        _invia_input_windows([
            (0x11, True), (0x41, True), (0x41, False), (0x11, False),
            (0x2E, True), (0x2E, False),
        ])
    finally:
        _rilascia_tasti_windows(0x41, 0x11, 0x2E)


def _fuoco_casella_testo(hwnd):
    """Clic secco al centro della casella, lontano dal microfono e dal tasto verde."""
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return
    larghezza = rettangolo.right - rettangolo.left
    altezza = rettangolo.bottom - rettangolo.top
    _clicca_breve(
        rettangolo.left + int(larghezza * 0.58),
        rettangolo.top + int(altezza * 0.93),
    )


def _messaggio_uscito(hwnd, secondi):
    """Vero se la casella si è svuotata. Il pulsante verde conta solo se prima c'era."""
    global _fondo_cache, _casella_svuotata

    limite = time.time() + max(1.6, secondi)
    if os.name == "nt":
        fine_rapida = time.time() + 0.45
        while time.time() < fine_rapida:
            copia = _copia_casella_rapida(hwnd)
            if copia == "":
                _casella_svuotata = True
                return True
            if time.time() >= fine_rapida:
                break
            _attesa_invio(0.04)
    visto_verde = False
    while True:
        if _sta_registrando(hwnd):
            _annulla_registrazione(hwnd)
            return False
        bozza = _leggi_bozza_whatsapp()
        if bozza == "VUOTA":
            _casella_svuotata = True
            return True
        if bozza.startswith("BOZZA:"):
            if time.time() >= limite:
                return False
            _attesa_invio(0.04)
            continue
        _fondo_cache = None
        if _punto_invio_verde(hwnd):
            visto_verde = True
        elif visto_verde and _stato_casella == "vuota":
            _casella_svuotata = True
            return True
        if time.time() >= limite:
            return False
        _attesa_invio(0.04)


def _invia_con_tasto_invio(hwnd, progresso, testo_atteso=None):
    """Il testo è già in casella: Invio parte subito, senza rileggere la finestra."""
    global _ultimo_motivo_invio
    _fase_invio("invio")
    if _sta_registrando(hwnd):
        _annulla_registrazione(hwnd)
        return False
    if testo_atteso is None:
        if not _leggi_bozza_whatsapp().startswith("BOZZA:") and not _punto_invio_verde(hwnd):
            return False
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        return False
    if testo_atteso is not None:
        _fuoco_casella_testo(hwnd)
        if not _invia_input_windows([(0x0D, True), (0x0D, False)]):
            _rilascia_tasti_windows(0x0D)
            _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
            return False
    else:
        esito_clic = _clicca_invia_windows(testo_atteso)
        if esito_clic == "bozza_diversa":
            return False
        if esito_clic is False:
            if not _fuoco_casella_automazione():
                _fuoco_casella_testo(hwnd)
                _attesa_invio(0.12, 0.84)
            if not _whatsapp_ha_il_fuoco(hwnd):
                _ultimo_motivo_invio = "WhatsApp Desktop ha perso il focus prima dell'invio."
                return False
            if not _invia_input_windows([(0x0D, True), (0x0D, False)]):
                _rilascia_tasti_windows(0x0D)
                _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
                return False
    _fase_invio("verifica")
    if _messaggio_uscito(hwnd, 5.0):
        if progresso is not None:
            progresso(0.9)
        return True
    return False


def _invia_col_pulsante_verde(hwnd, numero, testo, progresso):
    """Preme il pulsante verde solo quando il testo è nella casella, e controlla che esca."""
    _metti_whatsapp_cliccabile(hwnd)
    if _sta_registrando(hwnd):
        _annulla_registrazione(hwnd)
    punto = _aspetta_pulsante_verde(hwnd, 8)
    if not punto:
        _metti_whatsapp_cliccabile(hwnd)
        _porta_fuoco_whatsapp(hwnd)
        if not _apri_url_whatsapp("whatsapp://send", numero, testo):
            return False
        time.sleep(1.2)
        punto = _aspetta_pulsante_verde(hwnd, 6)
    if not punto:
        return False
    return _invia_con_tasto_invio(hwnd, progresso)


def _invia_con_whatsapp_desktop(numero, testo, progresso=None):
    """Apre la chat in WhatsApp Desktop e invia il testo con Invio."""
    _occupa_invio_whatsapp()
    try:
        _inizia_app_dietro()
        if sys.platform == "darwin":
            return _invia_con_whatsapp_desktop_mac_corpo(numero, testo, progresso)
        return _invia_con_whatsapp_desktop_corpo(numero, testo, progresso)
    finally:
        try:
            _ripristina_finestre()
        finally:
            _libera_invio_whatsapp()


def _invia_con_whatsapp_desktop_corpo(numero, testo, progresso=None):
    global _progresso_attivo
    _progresso_attivo = progresso
    try:
        return _invia_con_whatsapp_desktop_passi(numero, testo, progresso)
    finally:
        _progresso_attivo = None


def _invia_con_whatsapp_desktop_passi(numero, testo, progresso=None):
    global _ultimo_motivo_invio, _whatsapp_sopra, _blocco_nascondi, _casella_svuotata
    _casella_svuotata = False
    if os.name == "nt":
        import ctypes

        user32 = ctypes.windll.user32
        user32.OpenInputDesktop.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_uint]
        user32.OpenInputDesktop.restype = ctypes.c_void_p
        user32.CloseDesktop.argtypes = [ctypes.c_void_p]
        desktop = user32.OpenInputDesktop(0, False, 0x0100)
        if not desktop:
            _ultimo_motivo_invio = "Serve una sessione Windows interattiva per inviare da WhatsApp Desktop."
            return False
        user32.CloseDesktop(desktop)
    if progresso:
        progresso(0.08)
    _metti_app_dietro()
    _ricorda_chi_e_davanti()
    # Il link apre subito la chat di questa persona, anche se WhatsApp era già su un'altra.
    if not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    if progresso:
        progresso(0.18)
    if _whatsapp_segnala_numero_errato():
        return False
    hwnd = _finestra_whatsapp() or _attendi_finestra_whatsapp(8.0, progresso, 0.18, 0.5)
    if not hwnd:
        _rivela_whatsapp_nascosto()
        if not _apri_url_whatsapp("whatsapp://send", numero, testo):
            return False
        hwnd = _attendi_finestra_whatsapp(6.0, progresso, 0.35, 0.5)
    if not hwnd or _whatsapp_segnala_numero_errato():
        return False
    _whatsapp_sopra = hwnd
    _blocco_nascondi = True
    try:
        _metti_whatsapp_cliccabile(hwnd)
        if progresso:
            progresso(0.45)
        if not _apri_chat_con_testo(hwnd, numero, testo, link_gia_aperto=True):
            _ripristina_campo_testo_vuoto(hwnd)
            if not _accesso_desktop_whatsapp_pronto():
                return False
            _ultimo_motivo_invio = "WhatsApp Desktop non ha preparato il messaggio nella chat."
            return False
        if not _invia_con_tasto_invio(hwnd, progresso, testo_atteso=testo):
            _ripristina_campo_testo_vuoto(hwnd)
            if not _ultimo_motivo_invio:
                _ultimo_motivo_invio = "WhatsApp Desktop non ha confermato l'invio dalla chat."
            return False
        global _bozza_gia_scritta
        _bozza_gia_scritta = None
    finally:
        _blocco_nascondi = False
    if _whatsapp_segnala_numero_errato():
        return False
    return True


def _whatsapp_segnala_numero_errato():
    """Vero se WhatsApp ha aperto l'avviso che il numero non è valido."""
    import ctypes
    from ctypes import wintypes

    user32 = _user32()
    frasi = (
        "non è valido",
        "non valido",
        "numero di telefono",
        "invalid",
        "isn't on whatsapp",
        "non è su whatsapp",
        "non risulta",
    )
    trovata = False

    def testo_finestra(hwnd):
        lunghezza = user32.GetWindowTextLengthW(hwnd)
        if lunghezza <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(lunghezza + 1)
        user32.GetWindowTextW(hwnd, buffer, lunghezza + 1)
        return buffer.value.strip().lower()

    def callback(hwnd, _lparam):
        nonlocal trovata
        if not user32.IsWindowVisible(hwnd):
            return True
        titolo = testo_finestra(hwnd)
        if any(frase in titolo for frase in frasi):
            trovata = True
            return False
        return True

    enum_proc = _user32.tipo_enum(callback)
    user32.EnumWindows(enum_proc, 0)
    return trovata


def _nascondi_finestre_mac():
    """Sul Mac sposta fuori schermo solo WhatsApp e la finestra di WhatsApp Web."""
    if sys.platform != "darwin" or _mostra_accesso:
        return
    _osascript(
        """
tell application "System Events"
    if exists process "WhatsApp" then
        tell process "WhatsApp"
            repeat with f in windows
                try
                    set position of f to {-5000, -5000}
                    set size of f to {1100, 800}
                end try
            end repeat
        end tell
    end if
    repeat with nome in {"Google Chrome", "Microsoft Edge", "Chromium"}
        if exists process (nome as text) then
            tell process (nome as text)
                repeat with f in windows
                    try
                        set titolo to name of f as text
                        if titolo contains "WhatsApp" or titolo contains "whatsapp" then
                            set position of f to {-5000, -5000}
                        end if
                    end try
                end repeat
            end tell
        end if
    end repeat
end tell
""",
        timeout=4,
    )


def _nascondi_browser_mac():
    _nascondi_finestre_mac()


def _argomenti_browser_nascosto():
    """Il browser di WhatsApp Web nasce fuori dall'area visibile."""
    return [
        "--window-position=-32000,-32000",
        "--window-size=1100,800",
        "--disable-notifications",
    ]


def _mostra_whatsapp_sullo_schermo():
    """Mostra la finestra solo per entrare in WhatsApp."""
    if os.name == "nt":
        from ctypes import wintypes

        user32 = _prepara_spostamento_finestre()
        hwnd = _finestra_whatsapp()
        if not hwnd:
            return
        _mostra_finestra_whatsapp(hwnd)
        _sistema_pagina_davanti()
        user32.SetWindowPos(hwnd, wintypes.HWND(-2), 80, 60, 1100, 800, 0x0040)
        user32.SetForegroundWindow(hwnd)
        return
    if sys.platform == "darwin":
        _osascript(
            """
tell application "System Events"
    if exists process "WhatsApp" then
        tell process "WhatsApp"
            set frontmost to true
            if (count of windows) > 0 then
                set position of window 1 to {80, 60}
                set size of window 1 to {1100, 800}
            end if
        end tell
    end if
    repeat with nome in {"Google Chrome", "Microsoft Edge", "Chromium"}
        if exists process (nome as text) then
            tell process (nome as text)
                repeat with f in windows
                    try
                        set titolo to name of f as text
                        if titolo contains "WhatsApp" or titolo contains "whatsapp" then
                            set position of f to {80, 60}
                            set size of f to {1100, 800}
                            set frontmost to true
                        end if
                    end try
                end repeat
            end tell
        end if
    end repeat
end tell
""",
            timeout=4,
        )


def _web_chiede_accesso(pagina):
    """Vero se WhatsApp Web è ancora sulla pagina del codice QR."""
    for selettore in ("[data-testid='qrcode']", "div[data-ref]"):
        try:
            elemento = pagina.locator(selettore)
            if elemento.count() and elemento.first.is_visible(timeout=400):
                return True
        except Exception:
            continue
    try:
        testo = (pagina.locator("body").inner_text(timeout=800) or "").lower()
    except Exception:
        return False
    return any(
        frase in testo
        for frase in (
            "accedi a whatsapp",
            "log into whatsapp",
            "scan the qr",
            "scansiona",
            "codice qr",
            "collega un dispositivo",
            "link with phone number",
        )
    )


def _casella_web_pronta(casella):
    try:
        return casella.count() > 0 and casella.first.is_visible(timeout=400)
    except Exception:
        return False


def _agente_browser():
    if sys.platform == "darwin":
        sistema = "Macintosh; Intel Mac OS X 10_15_7"
    else:
        sistema = "Windows NT 10.0; Win64; x64"
    return (
        "Mozilla/5.0 ({sistema}) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ).format(sistema=sistema)


def _cartella_sessione_whatsapp():
    """Dove tenere i dati del browser su Windows: accanto al codice, o in AppData se installato."""
    if getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local"
        )
        return os.path.join(base, "10.5 Mario Ammirati", "whatsapp_session")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "whatsapp_session")


def _apri_browser_web(gestore, visibile):
    """Apre WhatsApp Web. Con l'accesso già fatto non crea nessuna finestra."""
    if sys.platform == "darwin":
        return _contesto_whatsapp_mac(gestore, visibile)
    cartella = _cartella_sessione_whatsapp()
    opzioni = {}
    if os.name == "nt":
        chrome_installato = any(
            os.path.isfile(os.path.join(os.environ.get(nome, ""), "Google", "Chrome", "Application", "chrome.exe"))
            for nome in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
        )
        opzioni["channel"] = "chrome" if chrome_installato else "msedge"
        if not chrome_installato:
            cartella = os.path.join(cartella, "msedge")
    os.makedirs(cartella, exist_ok=True)
    argomenti = ["--disable-notifications"]
    if not visibile:
        argomenti.append("--disable-blink-features=AutomationControlled")
    return gestore.chromium.launch_persistent_context(
        user_data_dir=cartella,
        headless=not visibile,
        viewport={"width": 1100, "height": 800},
        user_agent=_agente_browser(),
        args=argomenti,
        **opzioni,
    )


def collega_whatsapp_web():
    """Apre il QR solo su richiesta e chiude il browser appena collegato."""
    from playwright.sync_api import sync_playwright

    apri_lotto_whatsapp()
    try:
        with sync_playwright() as gestore:
            browser = _apri_browser_web(gestore, visibile=True)
            try:
                pagina = browser.pages[0] if browser.pages else browser.new_page()
                pagina.goto("https://web.whatsapp.com/", timeout=45000)
                pagina.locator("#pane-side").wait_for(state="visible", timeout=180000)
            finally:
                browser.close()
    finally:
        chiudi_lotto_whatsapp()


def _apri_sessione_web():
    """Tiene aperto WhatsApp Web per tutti i messaggi del lotto."""
    global _sessione_web
    if _sessione_web is not None:
        return _sessione_web[1]
    from playwright.sync_api import sync_playwright

    gestore = sync_playwright().start()
    try:
        browser = _apri_browser_web(gestore, visibile=True)
    except Exception:
        gestore.stop()
        raise
    _sessione_web = (gestore, browser)
    return browser


def _svuota_casella_web(casella):
    """Toglie dal campo Web la bozza del salone, così il testo nuovo non si attacca."""
    try:
        presente = casella.inner_text(timeout=1500)
    except Exception:
        return False
    if "10.5" not in (presente or ""):
        return True
    modificatore = "Meta" if sys.platform == "darwin" else "Control"
    try:
        casella.click(timeout=2000)
        casella.press(f"{modificatore}+a")
        casella.press("Backspace")
        fine = time.monotonic() + 2
        while time.monotonic() < fine:
            if "10.5" not in (casella.inner_text(timeout=1000) or ""):
                return True
            time.sleep(0.15)
    except Exception:
        return False
    return False


def _svuota_bozza_nel_browser(browser):
    """Prima di chiudere il browser, lascia vuoto il campo se c'è una bozza del salone."""
    try:
        if not browser.pages:
            return
        casella = browser.pages[0].locator("div[contenteditable='true'][data-tab='10']")
        if casella.count():
            _svuota_casella_web(casella)
    except Exception:
        pass


def _chiudi_sessione_web():
    """Chiude WhatsApp Web una sola volta, a lotto finito."""
    global _sessione_web
    if _sessione_web is None:
        return
    gestore, browser = _sessione_web
    _sessione_web = None
    try:
        _svuota_bozza_nel_browser(browser)
        browser.close()
    except Exception:
        pass
    try:
        gestore.stop()
    except Exception:
        pass


def _invia_pagina_web(browser, url, testo, segna):
    """Scrive e invia un messaggio nella finestra Web già aperta."""
    global _ultimo_motivo_invio
    pagina = browser.pages[0] if browser.pages else browser.new_page()
    pagina.goto(url, wait_until="domcontentloaded", timeout=45000)
    segna(0.45)
    casella = pagina.locator("div[contenteditable='true'][data-tab='10']")
    scadenza = time.time() + 20
    while time.time() < scadenza and not _casella_web_pronta(casella):
        if _web_chiede_accesso(pagina):
            break
        if not _pausa(0.4):
            return False
    if not _casella_web_pronta(casella) and _web_chiede_accesso(pagina):
        _ultimo_motivo_invio = "collegamento_web"
        return False
    if not _casella_web_pronta(casella):
        return False
    segna(0.70)
    parole = testo.split()
    if not parole:
        return False
    try:
        presente = " ".join(casella.inner_text(timeout=3000).split())
    except Exception:
        presente = ""
    if presente != " ".join(parole) and "10.5" in presente:
        if not _svuota_casella_web(casella):
            return False
        pagina.goto(url, wait_until="domcontentloaded", timeout=45000)
        scadenza_pronta = time.time() + 15
        while time.time() < scadenza_pronta and not _casella_web_pronta(casella):
            if not _pausa(0.25):
                return False
    scadenza = time.monotonic() + 5
    while casella.inner_text(timeout=3000).split() != parole:
        if time.monotonic() >= scadenza or not _pausa(0.25):
            return False
    segna(0.8)
    casella.press("Enter", timeout=3000)
    scadenza = time.monotonic() + 5
    while time.monotonic() < scadenza:
        if not _casella_piena(casella):
            segna(0.98)
            return True
        if not _pausa(0.25):
            break
    return False


def _invia_con_whatsapp_web(numero, testo, progresso=None):
    """Invia il messaggio con WhatsApp Web. La finestra si chiude a lotto finito."""
    from urllib.parse import quote

    global _whatsapp_sopra, _whatsapp_davanti_mac
    _whatsapp_sopra = None
    _whatsapp_davanti_mac = False

    def segna(frazione):
        if progresso:
            progresso(frazione)

    url = f"https://web.whatsapp.com/send?phone={numero}&text={quote(testo)}"
    segna(0.05)
    if _lotto_whatsapp > 0:
        try:
            return _invia_pagina_web(_apri_sessione_web(), url, testo, segna)
        except Exception:
            _chiudi_sessione_web()
            raise
    from playwright.sync_api import sync_playwright

    with sync_playwright() as gestore:
        browser = None
        try:
            browser = _apri_browser_web(gestore, visibile=True)
            return _invia_pagina_web(browser, url, testo, segna)
        finally:
            if browser is not None:
                try:
                    _svuota_bozza_nel_browser(browser)
                    browser.close()
                except Exception:
                    pass


def _casella_piena(casella):
    try:
        return bool(casella.inner_text(timeout=2000).strip())
    except Exception:
        return True

def _user32():
    if getattr(_user32, "libreria", None) is not None:
        return _user32.libreria
    user32 = ctypes.windll.user32
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.IsZoomed.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.c_void_p]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    user32.SetCursorPos.restype = wintypes.BOOL
    user32.mouse_event.argtypes = [
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t,
    ]
    user32.mouse_event.restype = None
    user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
    user32.MapVirtualKeyW.restype = ctypes.c_uint
    user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
    _user32.libreria = user32
    _user32.tipo_enum = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    return user32


def _finestra_whatsapp():
    user32 = _user32()
    trovate = []

    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        lunghezza = user32.GetWindowTextLengthW(hwnd)
        if lunghezza <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(lunghezza + 1)
        user32.GetWindowTextW(hwnd, buffer, lunghezza + 1)
        titolo = buffer.value.strip().lower()
        if _e_webview_whatsapp(hwnd):
            return True
        if titolo == "whatsapp" or titolo.startswith("whatsapp"):
            trovate.append(hwnd)
        return True

    enum_proc = _user32.tipo_enum(callback)
    user32.EnumWindows(enum_proc, 0)
    if trovate:
        return trovate[0]
    esistenti = [hwnd for hwnd in _finestre_con_whatsapp() if not _e_webview_whatsapp(hwnd)]
    if esistenti:
        return esistenti[0]
    if not _nascondi_whatsapp:
        return None
    _rivela_whatsapp_nascosto()
    user32.EnumWindows(enum_proc, 0)
    return trovate[0] if trovate else None


def _attendi_finestra_whatsapp(secondi, progresso=None, da=None, a=None):
    inizio = time.time()
    scadenza = inizio + secondi
    while time.time() < scadenza:
        if _whatsapp_segnala_numero_errato():
            return None
        if progresso is not None and da is not None and a is not None and secondi > 0:
            fatto = min(1.0, (time.time() - inizio) / secondi)
            progresso(da + (a - da) * fatto)
        hwnd = _finestra_whatsapp()
        if hwnd:
            if progresso is not None and a is not None:
                progresso(a)
            return hwnd
        if not _pausa(0.05, interrompi=_whatsapp_segnala_numero_errato):
            return None
    return None


def _titolo_finestra(hwnd):
    if not hwnd:
        return ""
    user32 = _user32()
    lunghezza = user32.GetWindowTextLengthW(hwnd)
    if lunghezza <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(lunghezza + 1)
    user32.GetWindowTextW(hwnd, buffer, lunghezza + 1)
    return buffer.value.strip()


def _whatsapp_ha_il_fuoco(hwnd):
    """Vero se i tasti finiscono su WhatsApp e non sulla finestra del programma."""
    if not hwnd or os.name != "nt":
        return False
    user32 = _user32()
    attivo = user32.GetForegroundWindow()
    if not attivo:
        return False
    if attivo == hwnd or _e_finestra_whatsapp(attivo):
        return True
    if _e_webview_whatsapp(attivo) and "whatsapp" in _titolo_finestra(attivo).lower():
        return True
    return user32.GetAncestor(attivo, 2) == hwnd


def _porta_fuoco_whatsapp(hwnd):
    """Porta davanti la finestra di WhatsApp, non la pagina interna bianca."""
    import ctypes
    from ctypes import wintypes

    if not hwnd or os.name != "nt":
        return False
    if _e_webview_whatsapp(hwnd):
        principali = _finestre_con_whatsapp()
        if not principali:
            return False
        hwnd = principali[0]
    user32 = _user32()
    if user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
        user32.ShowWindow(hwnd, 9)
    _sistema_pagina_davanti()
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    processo = wintypes.DWORD()
    thread_loro = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(processo))
    thread_nostro = kernel32.GetCurrentThreadId()
    davanti = user32.GetForegroundWindow()
    thread_davanti = user32.GetWindowThreadProcessId(davanti, ctypes.byref(processo)) if davanti else 0
    attaccati = []

    def attacca(origine, destinazione):
        if origine and destinazione and origine != destinazione:
            if user32.AttachThreadInput(origine, destinazione, True):
                attaccati.append((origine, destinazione))

    attacca(thread_nostro, thread_davanti)
    attacca(thread_nostro, thread_loro)
    try:
        user32.AllowSetForegroundWindow(0xFFFFFFFF)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
        if not _whatsapp_ha_il_fuoco(hwnd):
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 2, 0)
            user32.SetForegroundWindow(hwnd)
            user32.SetFocus(hwnd)
    finally:
        for origine, destinazione in attaccati:
            user32.AttachThreadInput(origine, destinazione, False)
        _sistema_pagina_davanti()
    return _whatsapp_ha_il_fuoco(hwnd)


def _premi_invio_su_finestra(hwnd, testo, rimetti_grande=False, progresso=None):
    """Invia con i tasti, tenendo la finestra invisibile."""
    del rimetti_grande
    _rivela_whatsapp_nascosto()
    _porta_fuoco_whatsapp(hwnd)
    if not _pausa(0.35, progresso, 0.5, 0.62):
        return False
    return _invia_dagli_appunti_windows(hwnd, testo, progresso)


def _invia_invio_senza_mostrare(hwnd):
    """Manda Invio alla finestra nascosta, senza attivarla."""
    import ctypes
    from ctypes import wintypes

    if not hwnd:
        return
    user32 = _user32()
    if not getattr(_user32, "chiusura_pronta", False):
        user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.PostMessageW.restype = wintypes.BOOL
        _user32.chiusura_pronta = True
    scan = user32.MapVirtualKeyW(0x0D, 0) & 0xFF
    premuto = 1 | (scan << 16)
    rilasciato = premuto | (1 << 30) | (1 << 31)
    user32.PostMessageW(hwnd, 0x0100, 0x0D, premuto)
    user32.PostMessageW(hwnd, 0x0101, 0x0D, rilasciato)
