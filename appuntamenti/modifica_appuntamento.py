from datetime import datetime, timedelta
from PySide6.QtCore import QDate, QSize, QStringListModel, Qt, QTime
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCompleter,
    QDateEdit,
    QDialog,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QButtonGroup,
    QWidget,
)

from core import db
from core import style
from core.style import FONT_FORM, FONT_INPUT,FONT_BUTTON


class DialogModificaAppuntamento(QDialog):
    """Finestra di dialogo pop-up per modificare un appuntamento esistente."""

    def __init__(self, dati_appuntamento, parent=None):
        super().__init__(parent)
        self.setWindowTitle("✏️ Modifica Appuntamento")
        self.setFixedSize(1000, 690)
        self.setAttribute(Qt.WA_QuitOnClose, False)
        
        self.dati = dati_appuntamento
        self.sola_lettura = self._giorno_gia_passato()
        self.init_ui()
        self.aggiorna_autocompletamento()
        self.aggiorna_orari_disponibili()
        if self.sola_lettura:
            self._blocca_campi()
        self._data_iniziale = self.input_data.date().toString("yyyy-MM-dd")
        self._ora_iniziale = self._hhmm(self.combo_ora.currentText())

    def init_ui(self):
        form_layout = QVBoxLayout()
        self.setLayout(form_layout)
        self.setStyleSheet(
            """
            QLineEdit {
                background-color: #FFFFFF;
                border: 1px solid #D8CDB8;
                border-radius: 10px;
                padding: 6px 14px;
                color: #2E2923;
            }
            QComboBox, QDateEdit {
                background-color: #FFFFFF;
                border: 1px solid #D8CDB8;
                border-radius: 10px;
                padding: 6px 58px 6px 14px;
                color: #2E2923;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border: 2px solid #B08D3E;
                background-color: #FFFDF8;
            }
            QDateEdit QLineEdit {
                border: none;
                background: transparent;
                padding: 0px 4px;
                min-height: 0px;
            }
            QComboBox::drop-down, QDateEdit::drop-down {
                subcontrol-origin: margin;
                subcontrol-position: center right;
                width: 52px;
                border: none;
                background: transparent;
            }
            QDateEdit::down-arrow {
                image: url("image/calendario.png");
                width: 34px;
                height: 34px;
            }
            QComboBox::down-arrow {
                image: url("image/orologio.png");
                width: 34px;
                height: 34px;
            }
            """
        )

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
        self.input_cliente.setFixedHeight(54)
        self.input_cliente.setPlaceholderText("es. Mario Rossi")

        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.input_cliente.setCompleter(self.completer)
        from interfaccia.widgets_utili import arrotonda_suggerimenti
        arrotonda_suggerimenti(self.completer)

        self.completer.activated.connect(self._on_cliente_selezionato)
        self.input_cliente.editingFinished.connect(self._auto_compila_telefono)

        form_layout.addWidget(self.input_cliente)

        # --- TELEFONO ---
        lbl_telefono = QLabel("Telefono:")
        lbl_telefono.setFont(FONT_FORM)
        form_layout.addWidget(lbl_telefono)

        self.input_telefono = QLineEdit(str(self.dati.get("telefono", "")))
        self.input_telefono.setFont(FONT_INPUT)
        self.input_telefono.setFixedHeight(54)
        self.input_telefono.setPlaceholderText("es. 333 123 4567")
        form_layout.addWidget(self.input_telefono)

        # --- DATA ---
        lbl_data = QLabel("Data Appuntamento:")
        lbl_data.setFont(FONT_FORM)
        form_layout.addWidget(lbl_data)

        self.input_data = QDateEdit()
        self.input_data.setFont(FONT_INPUT)
        self.input_data.setFixedHeight(54)
        self.input_data.setDisplayFormat("dd/MM/yyyy")
        self.input_data.setCalendarPopup(True)
        self.input_data.lineEdit().setReadOnly(True)

        oggi = QDate.currentDate()
        fine_anni = QDate(oggi.year() + 10, 12, 31)
        qdate = QDate.fromString(str(self.dati.get("data_appuntamento")), "yyyy-MM-dd")
        if not qdate.isValid():
            qdate = oggi
        # Il giorno già passato resta visibile solo se è quello dell'appuntamento.
        # Non si può scegliere un giorno precedente a oggi.
        minimo = qdate if qdate < oggi else oggi
        self.input_data.setDateRange(minimo, fine_anni)
        self.input_data.setDate(qdate)

        calendar = self.input_data.calendarWidget()
        calendar.setMinimumSize(QSize(500, 400))
        calendar.setFont(FONT_INPUT)
        calendar.setStyleSheet(style.CALENDAR_NUOVO_APPUNTAMENTO_STYLE)
        calendar.setDateRange(minimo, fine_anni)

        from interfaccia.widgets_utili import integra_menu_anno, integra_menu_mesi, abilita_click_apri_calendario
        integra_menu_anno(calendar, anno_limite=fine_anni.year(), anno_minimo=minimo.year())
        integra_menu_mesi(calendar)
        form_layout.addWidget(self.input_data)
        abilita_click_apri_calendario(
            self.input_data,
            popup_style=style.CALENDAR_NUOVO_APPUNTAMENTO_STYLE,
            data_minima=minimo,
        )
        
        self.input_data.dateChanged.connect(self.aggiorna_orari_disponibili)
        calendar.selectionChanged.connect(self.aggiorna_orari_disponibili)
        calendar.clicked.connect(self.aggiorna_orari_disponibili)
        calendar.currentPageChanged.connect(lambda y, m: self.aggiorna_orari_disponibili())

        # --- ORA ---
        lbl_ora = QLabel("Ora Appuntamento:")
        lbl_ora.setFont(FONT_FORM)
        form_layout.addWidget(lbl_ora)

        from interfaccia.widgets_utili import ComboOrario
        self.combo_ora = ComboOrario()
        self.combo_ora.setFont(FONT_INPUT)
        self.combo_ora.setFixedHeight(54)
        self.combo_ora.setMaxVisibleItems(8)
        form_layout.addWidget(self.combo_ora)

        # --- OPERATORE / PARRUCCHIERE ---
        lbl_operatore = QLabel("Operatore / Parrucchiere:")
        lbl_operatore.setFont(FONT_FORM)
        form_layout.addWidget(lbl_operatore)

        layout_operatori = QHBoxLayout()
        self.radio_mario = QRadioButton("Mario")
        self.radio_mario.setFont(FONT_INPUT)
        self.radio_mario.setStyleSheet(style.STYLE_RADIO_OPERATORE)
        self.radio_daniela = QRadioButton("Daniela")
        self.radio_daniela.setFont(FONT_INPUT)
        self.radio_daniela.setStyleSheet(style.STYLE_RADIO_OPERATORE)
        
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
        from interfaccia.widgets_utili import abilita_auto_puntini
        abilita_auto_puntini(self.input_note)
        form_layout.addWidget(self.input_note)

        # --- PULSANTE SALVA ---
        self.btn_salva = QPushButton("💾 Salva Modifiche")
        self.btn_salva.setAutoDefault(False)
        self.btn_salva.setDefault(False)
        self.btn_salva.setFont(FONT_BUTTON)
        self.btn_salva.setStyleSheet(style.BTN_SALVA_STYLE)
        self.btn_salva.clicked.connect(self.salva)
        form_layout.addWidget(self.btn_salva)

        form_layout.addStretch()

    def _giorno_gia_passato(self):
        """True se il giorno dell'appuntamento è precedente a oggi."""
        valore = self.dati.get("data_appuntamento")
        if isinstance(valore, QDate):
            giorno = valore
        elif hasattr(valore, "year") and hasattr(valore, "month") and hasattr(valore, "day"):
            giorno = QDate(int(valore.year), int(valore.month), int(valore.day))
        else:
            testo = str(valore or "").strip()[:10]
            giorno = QDate.fromString(testo, "yyyy-MM-dd")
            if not giorno.isValid():
                giorno = QDate.fromString(testo, "dd/MM/yyyy")
        return giorno.isValid() and giorno < QDate.currentDate()

    def _blocca_campi(self):
        """Giorno già passato: si può cambiare solo la nota."""
        self.input_cliente.setReadOnly(True)
        self.input_telefono.setReadOnly(True)
        self.input_data.setProperty("solo_visualizzazione", True)
        self.input_data.setFocusPolicy(Qt.NoFocus)
        linea = self.input_data.lineEdit()
        if linea is not None:
            linea.setReadOnly(True)
            linea.setFocusPolicy(Qt.NoFocus)
        popup = getattr(self.input_data, "_calendario_popup", None)
        if popup is not None:
            popup.close()
        self.combo_ora.setEnabled(False)
        self.radio_mario.setEnabled(False)
        self.radio_daniela.setEnabled(False)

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
        self.combo_ora.sospendi_tendina()
        self.combo_ora.blockSignals(True)
        try:
            if self.sola_lettura:
                self.combo_ora.clear()
                ora_raw = str(self.dati.get("ora_appuntamento", ""))[:5]
                self.combo_ora.addItem(ora_raw)
                self.combo_ora.setEnabled(False)
                return
            self.combo_ora.clear()

            btn_op = self.group_operatori.checkedButton()
            operatore = btn_op.text() if btn_op else "Mario"
            data_selezionata = self.input_data.date().toString("yyyy-MM-dd")

            fmt = "%H:%M"
            t_curr = datetime.strptime("08:00", fmt)
            t_end = datetime.strptime("21:00", fmt)
            tutti_slot = []
            while t_curr <= t_end:
                tutti_slot.append(t_curr.strftime(fmt))
                t_curr += timedelta(minutes=15)

            orari_occupati = self._estrai_orari_occupati(data_selezionata, operatore)
            adesso = datetime.now().replace(second=0, microsecond=0)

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

                try:
                    slot_dt = datetime.strptime(
                        "{data} {ora}".format(data=data_selezionata, ora=slot),
                        "%Y-%m-%d %H:%M",
                    )
                except ValueError:
                    continue
                if slot_dt < adesso and not is_orario_corrente:
                    continue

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
        finally:
            self.combo_ora.blockSignals(False)
            self.combo_ora.riprendi_tendina()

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

    def salva(self):
        if self.sola_lettura:
            self._salva_solo_note()
            return
        btn_op = self.group_operatori.checkedButton()
        operatore = btn_op.text() if btn_op else "Mario"
        cliente = " ".join(self.input_cliente.text().split())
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

        try:
            nuovo_momento = datetime.strptime(
                "{data} {ora}".format(data=data, ora=ora_selezionata),
                "%Y-%m-%d %H:%M",
            )
        except ValueError:
            QMessageBox.warning(self, "Attenzione", "Ora non valida.")
            return
        ora_originale = str(self.dati.get("ora_appuntamento", ""))[:5]
        data_originale = str(self.dati.get("data_appuntamento", ""))[:10]
        sta_spostando = data != data_originale or ora_selezionata != ora_originale
        if sta_spostando and nuovo_momento < datetime.now().replace(second=0, microsecond=0):
            QMessageBox.warning(
                self, "Attenzione",
                "Non puoi spostare l'appuntamento a un giorno o a un orario già passato.",
            )
            self.aggiorna_orari_disponibili()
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
        from interfaccia.widgets_utili import normalizza_nota, testo_campo_nota_semplice
        note = normalizza_nota(testo_campo_nota_semplice(self.input_note))

        if not cliente or not telefono:
            QMessageBox.warning(
                self,
                "Attenzione",
                "Compila sia il campo Cliente che il Telefono!",
            )
            return

        deve_inviare = (
            nuovo_momento >= datetime.now()
            and self._data_o_ora_cambiate(data, ora_selezionata)
        )
        messaggio_whatsapp = None
        if deve_inviare:
            from appuntamenti.nuovo_appuntamento import (
                testo_promemoria_whatsapp,
            )
            messaggio_whatsapp = testo_promemoria_whatsapp(
                cliente, ora_selezionata, self.input_data.date(), operatore, spostato=True,
            )

        nome_prima = " ".join(str(self.dati.get("cliente") or "").split())
        telefono_prima = str(self.dati.get("telefono") or "").strip() or telefono
        if cliente != nome_prima:
            try:
                db.rinomina_persona(nome_prima, telefono_prima, cliente)
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Errore Salvataggio",
                    "Impossibile aggiornare il nome su tutti gli appuntamenti:\n{errore}".format(errore=e),
                )
                return

        try:
            db.update_appuntamento(
                self.dati["id"], cliente, telefono, data, ora_db, note,
                operatore=operatore, messaggio_whatsapp=messaggio_whatsapp,
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore Salvataggio",
                "Errore durante l'aggiornamento dell'appuntamento e della coda messaggi:\n{errore}".format(errore=e),
            )
            return

        self._sincronizza_nota_cartella(cliente, data, note)
        self._registra_modifica_locale(
            cliente, telefono, data, ora_selezionata, note, operatore, nome_prima, telefono_prima,
        )

        self.accept()

    def _salva_solo_note(self):
        """Sul giorno già passato si aggiorna soltanto la nota."""
        from interfaccia.widgets_utili import normalizza_nota, testo_campo_nota_semplice

        cliente = str(self.dati.get("cliente") or "").strip()
        telefono = str(self.dati.get("telefono") or "")
        data = str(self.dati.get("data_appuntamento") or "")[:10]
        ora = self._hhmm(self.dati.get("ora_appuntamento"))
        ora_db = "{ora}:00".format(ora=ora) if ora else "00:00:00"
        operatore = str(self.dati.get("operatore") or "Mario")
        note = normalizza_nota(testo_campo_nota_semplice(self.input_note))
        try:
            db.update_appuntamento(
                self.dati["id"], cliente, telefono, data, ora_db, note, operatore=operatore
            )
        except Exception as e:
            QMessageBox.critical(
                self, "Errore", "Impossibile aggiornare la nota:\n{errore}".format(errore=e)
            )
            return
        self._sincronizza_nota_cartella(cliente, data, note)
        self._registra_modifica_locale(cliente, telefono, data, ora, note, operatore, cliente, telefono)
        self.accept()

    def _sincronizza_nota_cartella(self, cliente, data, note):
        """La nota dell'appuntamento e quella della cartella restano la stessa."""
        vecchio = str(self.dati.get("cliente") or "").strip()
        vecchia_data = str(self.dati.get("data_appuntamento") or "")[:10]
        try:
            if vecchio and vecchia_data and (
                vecchio.lower() != cliente.strip().lower() or vecchia_data != data
            ):
                if not db.cliente_ha_appuntamento_in_data(vecchio, vecchia_data):
                    db.elimina_nota_paziente(vecchio, vecchia_data)
            db.sincronizza_nota_giorno(
                cliente, data, note, app_id=self.dati.get("id")
            )
        except Exception as e:
            print(f"Sync nota cartella: {e}")

    @staticmethod
    def _hhmm(valore):
        testo = str(valore or "").strip()
        if " " in testo:
            testo = testo.split()[-1]
        if ":" not in testo:
            return ""
        parti = testo.split(":")
        try:
            return f"{int(parti[0]):02d}:{int(parti[1]):02d}"
        except ValueError:
            return testo[:5]

    def _data_o_ora_cambiate(self, data, ora):
        """Il messaggio parte solo se il giorno o l'orario sono diversi da quelli aperti."""
        return data != self._data_iniziale or self._hhmm(ora) != self._ora_iniziale

    def _registra_modifica_locale(self, cliente, telefono, data, ora, note, operatore, nome_prima, telefono_prima):
        """Aggiorna solo questo appuntamento nell'elenco già aperto."""
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is None:
            return
        if cliente != nome_prima:
            finestra.rinomina_appuntamenti_locali(nome_prima, telefono_prima, cliente, ridisegna=False)
        aggiornato = dict(self.dati)
        aggiornato.update({
            "cliente": cliente,
            "telefono": telefono,
            "data_appuntamento": str(data)[:10],
            "ora_appuntamento": str(ora)[:5],
            "note": note,
            "operatore": operatore,
        })
        if (
            str(data)[:10] != str(self.dati.get("data_appuntamento") or "")[:10]
            or self._hhmm(ora) != self._hhmm(self.dati.get("ora_appuntamento"))
        ):
            aggiornato["promemoria_inviato"] = 1 if db.sotto_le_ventiquattro_ore(data, ora) else 0
        finestra.unisci_appuntamento_locale(aggiornato)
        self._agenda_aggiornata = True
