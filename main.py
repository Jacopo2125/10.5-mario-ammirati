import signal
import sys
import os
import threading

if sys.platform == "darwin" and getattr(sys, "frozen", False):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "0"

from core import config, db
from core import style
from core.percorsi import risorsa
from PySide6.QtCore import QDate, QLoggingCategory, QObject, QTime, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QLabel,
)

# Sul Mac la coda riprova da sola dopo un permesso concesso, senza doppioni.
ATTESE_RIPROVA_CODA_MAC = (60, 120, 300, 600)


def _firma_elenco(elenco):
    """Impronta dei dati già a schermo: se non cambia, non si ridisegna."""
    firma = []
    for voce in elenco or []:
        firma.append((
            voce.get("id"),
            voce.get("cliente"),
            voce.get("telefono"),
            str(voce.get("data_appuntamento") or ""),
            str(voce.get("ora_appuntamento") or ""),
            voce.get("operatore"),
            voce.get("prezzi"),
            voce.get("note"),
            voce.get("durata_minuti"),
            voce.get("promemoria_inviato"),
            voce.get("servizi_selezionati"),
        ))
    return tuple(firma)


class _AvvisoCaricamento(QObject):
    pronti = Signal(int, object, object)


class _AvvisoCodaWhatsApp(QObject):
    aggiornato = Signal(object)
    collegato = Signal(str)


class MarioammiratiApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("10.5 - MARIO AMMIRATI")
        self.resize(1150, 700)

        central_widget = QWidget()
        central_widget.setObjectName("centralRoot")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(5, 5, 5, 5)

        riga_logo = QHBoxLayout()
        riga_logo.setSpacing(6)
        riga_logo.setContentsMargins(0, 0, 0, 0)
        parti_logo = (
            risorsa("image", "logo_10.5_numero.png"),
            risorsa("image", "logo_mario_ammirati.png"),
        )
        self._parti_logo = []
        self.label_logo = None
        for percorso in parti_logo:
            etichetta = QLabel()
            etichetta.setStyleSheet("background: transparent; border: none;")
            etichetta.setAlignment(Qt.AlignVCenter | Qt.AlignHCenter)
            etichetta.setScaledContents(False)
            if os.path.exists(percorso):
                riga_logo.addWidget(etichetta)
                self._parti_logo.append((etichetta, percorso))
                if self.label_logo is None:
                    self.label_logo = etichetta
        self._aggiorna_logo()
        if self.label_logo is None:
            self.label_logo = QLabel("<b>10.5 MARIO AMMIRATI</b>")
            self.label_logo.setStyleSheet("background: transparent; border: none;")
            riga_logo.addWidget(self.label_logo)

        header_layout.addStretch()
        header_layout.addLayout(riga_logo)
        header_layout.addStretch()
        main_layout.addLayout(header_layout)

        self.tabs = QTabWidget()
        if hasattr(style, "FONT_FORM"):
            self.tabs.tabBar().setFont(style.FONT_FORM)
        if hasattr(style, "TAB_WIDGET_STYLE"):
            self.tabs.setStyleSheet(style.TAB_WIDGET_STYLE)

        self.tab_appuntamenti = QWidget()
        self.tab_pazienti = QWidget()
        self.tab_cartella_cliente = QWidget()
        self.tab_prodotti = QWidget()

        self.tabs.addTab(self.tab_appuntamenti, "📋 Gestione Appuntamenti")
        self.tabs.addTab(self.tab_pazienti, "👥 Tabella Clienti")
        self.tabs.addTab(self.tab_cartella_cliente, "📁 Cartella Cliente")
        self.tabs.addTab(self.tab_prodotti, "📦 Listino prodotti 10.5")

        if hasattr(style, "FONT_BUTTON"):
            self.tabs.setFont(style.FONT_BUTTON)

        main_layout.addWidget(self.tabs)

        self._schede_pronte = set()
        self._elenco_appuntamenti = []
        self._firma_elenco = None
        self._generazione = 0
        self._caricamento_in_corso = False
        self._ricarica_in_coda = False
        self._dialoghi_aperti = []
        self._avviso = _AvvisoCaricamento(self)
        self._avviso.pronti.connect(self._applica_caricamento)

        self.tabs.currentChanged.connect(self._mostra_scheda)
        self._mostra_scheda(0)

        self.timer_refresh = QTimer(self)
        self.timer_refresh.setInterval(10000)
        self.timer_refresh.timeout.connect(self.carica_appuntamenti)
        self.timer_refresh.start()

        self._coda_whatsapp_in_corso = False
        self._chiusura_richiesta = threading.Event()
        self._collegamento_whatsapp_in_corso = False
        self._whatsapp_da_collegare = False
        self._richiesta_coda_whatsapp = False
        self._messaggi_whatsapp_in_attesa = 0
        self._avviso_coda_whatsapp = _AvvisoCodaWhatsApp(self)
        self._avviso_coda_whatsapp.aggiornato.connect(self._coda_whatsapp_completata)
        self._avviso_coda_whatsapp.collegato.connect(self._collegamento_whatsapp_completato)
        self.btn_coda_whatsapp = QPushButton("WhatsApp: controllo coda…")
        self.btn_coda_whatsapp.setEnabled(False)
        self.btn_coda_whatsapp.clicked.connect(self._mostra_coda_whatsapp)
        self.tabs.setCornerWidget(self.btn_coda_whatsapp, Qt.TopRightCorner)
        self.timer_coda_whatsapp = QTimer(self)
        self.timer_coda_whatsapp.setInterval(3000)
        self.timer_coda_whatsapp.timeout.connect(self._aggiorna_conteggio_coda_whatsapp)
        self.timer_coda_whatsapp.start()
        self._tentativi_coda_mac = 0
        self._timer_riprova_coda_mac = QTimer(self)
        self._timer_riprova_coda_mac.setSingleShot(True)
        self._timer_riprova_coda_mac.timeout.connect(self._riprova_coda_mac)
        QTimer.singleShot(0, self._avvia_coda_whatsapp)

    def _aggiorna_conteggio_coda_whatsapp(self):
        """Aggiorna il numero in attesa. Non apre WhatsApp."""
        if (
            self._chiusura_richiesta.is_set()
            or self._coda_whatsapp_in_corso
            or self._collegamento_whatsapp_in_corso
            or self._whatsapp_da_collegare
        ):
            return

        def lavoro():
            try:
                riepilogo = db.whatsapp_outbox_riepilogo()
            except Exception as errore:
                riepilogo = {"errore": str(errore)}
            self._avviso_coda_whatsapp.aggiornato.emit(({"esito": "controllo"}, riepilogo))

        threading.Thread(target=lavoro, daemon=True).start()

    def _avvia_coda_whatsapp(self):
        """Invia i messaggi in coda. All'apertura parte una volta sola, se ce n'è almeno uno."""
        if (
            self._chiusura_richiesta.is_set()
            or self._coda_whatsapp_in_corso
            or self._collegamento_whatsapp_in_corso
        ):
            return
        if self._whatsapp_da_collegare:
            from appuntamenti.invio_whatsapp import _whatsapp_desktop_disponibile

            if not _whatsapp_desktop_disponibile():
                return
            self._whatsapp_da_collegare = False
        self._richiesta_coda_whatsapp = False
        self._coda_whatsapp_in_corso = True

        def lavoro():
            try:
                from appuntamenti.coda_whatsapp import invia_messaggi_in_coda
                esito = invia_messaggi_in_coda(arresto=self._chiusura_richiesta)
            except Exception as errore:
                esito = {"esito": "errore", "errore": str(errore)}
            try:
                riepilogo = db.whatsapp_outbox_riepilogo()
            except Exception as errore:
                riepilogo = {"errore": str(errore)}
            self._avviso_coda_whatsapp.aggiornato.emit((esito, riepilogo))

        threading.Thread(target=lavoro, daemon=True).start()

    def richiedi_invio_coda_whatsapp(self):
        """Avvia subito la coda dopo un'operazione che ha accodato un messaggio."""
        self._richiesta_coda_whatsapp = True
        if not self._coda_whatsapp_in_corso:
            QTimer.singleShot(0, self._avvia_coda_whatsapp)

    def _coda_whatsapp_completata(self, dati):
        esito, riepilogo = dati
        solo_conteggio = esito.get("esito") == "controllo"
        if not solo_conteggio:
            self._coda_whatsapp_in_corso = False
        if self._chiusura_richiesta.is_set():
            if not solo_conteggio:
                self.close()
            return
        if "errore" not in riepilogo:
            self._messaggi_whatsapp_in_attesa = sum(
                riepilogo.get(stato, 0) for stato in ("pending", "sending")
            )
        if esito.get("esito") == "collegamento_web":
            self._whatsapp_da_collegare = True
            self.btn_coda_whatsapp.setText("WhatsApp: da collegare")
            self.btn_coda_whatsapp.setToolTip("Apri la coda e scegli Collega WhatsApp Web.")
            self.btn_coda_whatsapp.setEnabled(True)
            return
        self.btn_coda_whatsapp.setEnabled(False)
        if "errore" in riepilogo or esito.get("esito") == "errore":
            self.btn_coda_whatsapp.setText("WhatsApp: stato non disponibile")
            self.btn_coda_whatsapp.setToolTip(riepilogo.get("errore") or esito["errore"])
            return
        in_attesa = self._messaggi_whatsapp_in_attesa
        self.btn_coda_whatsapp.setText(f"WhatsApp: {in_attesa} in attesa")
        self.btn_coda_whatsapp.setToolTip("")
        if sys.platform == "darwin":
            da_verificare = sum(riepilogo.get(stato, 0) for stato in ("uncertain", "failed"))
            if da_verificare:
                self.btn_coda_whatsapp.setText(f"WhatsApp: {in_attesa} in attesa, {da_verificare} da verificare")
            self.btn_coda_whatsapp.setEnabled(bool(in_attesa or da_verificare))
            self.btn_coda_whatsapp.setToolTip(
                esito.get("errore") or "Apri la coda per vedere il dettaglio degli invii."
            )
            if not solo_conteggio:
                self._programma_riprova_coda_mac(esito, in_attesa, da_verificare)
        if not solo_conteggio and self._richiesta_coda_whatsapp:
            QTimer.singleShot(0, self._avvia_coda_whatsapp)

    def _programma_riprova_coda_mac(self, esito, in_attesa, da_verificare):
        """Riprova i messaggi rimasti in attesa, con pause crescenti.

        Non riparte se c'è un invio incerto da verificare: un doppione sarebbe
        peggio di un messaggio in ritardo.
        """
        if self._chiusura_richiesta.is_set():
            self._timer_riprova_coda_mac.stop()
            return
        if esito.get("esito") in ("sent", "vuota"):
            self._tentativi_coda_mac = 0
            self._timer_riprova_coda_mac.stop()
            return
        if esito.get("esito") != "in_attesa" or da_verificare or not in_attesa:
            return
        indice = min(self._tentativi_coda_mac, len(ATTESE_RIPROVA_CODA_MAC) - 1)
        self._tentativi_coda_mac += 1
        self._timer_riprova_coda_mac.start(ATTESE_RIPROVA_CODA_MAC[indice] * 1000)

    def _riprova_coda_mac(self):
        if (
            self._chiusura_richiesta.is_set()
            or self._coda_whatsapp_in_corso
            or self._collegamento_whatsapp_in_corso
            or self._whatsapp_da_collegare
        ):
            return
        self._richiesta_coda_whatsapp = True
        self._avvia_coda_whatsapp()

    def _avvia_collegamento_whatsapp(self, dialogo):
        if self._chiusura_richiesta.is_set():
            return
        if self._collegamento_whatsapp_in_corso or self._coda_whatsapp_in_corso:
            QMessageBox.information(dialogo, "WhatsApp Web", "È già in corso un'operazione WhatsApp.")
            return
        self._collegamento_whatsapp_in_corso = True
        self.btn_coda_whatsapp.setText("WhatsApp: collegamento in corso")
        dialogo.accept()

        def lavoro():
            try:
                from appuntamenti.invio_whatsapp import collega_whatsapp_web
                collega_whatsapp_web()
            except Exception as errore:
                self._avviso_coda_whatsapp.collegato.emit(str(errore))
            else:
                self._avviso_coda_whatsapp.collegato.emit("")

        threading.Thread(target=lavoro, daemon=True).start()

    def _collegamento_whatsapp_completato(self, errore):
        self._collegamento_whatsapp_in_corso = False
        if self._chiusura_richiesta.is_set():
            self.close()
            return
        self._whatsapp_da_collegare = bool(errore)
        if errore:
            self.btn_coda_whatsapp.setText("WhatsApp: da collegare")
            QMessageBox.warning(self, "WhatsApp Web", f"Collegamento non completato.\n{errore}")
        else:
            self._avvia_coda_whatsapp()

    def _mostra_coda_whatsapp(self):
        if self._collegamento_whatsapp_in_corso:
            return
        if sys.platform != "darwin" and not self._whatsapp_da_collegare:
            return
        try:
            righe = db.whatsapp_outbox_aperti()
        except Exception as errore:
            QMessageBox.warning(self, "Coda WhatsApp", f"Impossibile leggere la coda:\n{errore}")
            return
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Coda WhatsApp: verifica messaggi")
        dialogo.resize(620, 360)
        layout = QVBoxLayout(dialogo)
        layout.addWidget(QLabel(
            "Per gli invii incerti, controlla la chat WhatsApp prima di scegliere "
            "se il messaggio è già partito o va ritentato."
        ))
        elenco = QListWidget(dialogo)
        layout.addWidget(elenco, 1)
        nomi_stato = {
            "pending": "In attesa",
            "sending": "Invio in corso",
            "uncertain": "Da verificare",
            "failed": "Non confermato",
        }
        nomi_azione = {
            "nuovo": "Nuovo appuntamento",
            "modifica": "Modifica",
            "eliminazione": "Eliminazione",
            "promemoria": "Promemoria",
        }
        for riga in righe:
            stato = str(riga.get("status") or "")
            creato = riga.get("created_at")
            if hasattr(creato, "strftime"):
                creato = creato.strftime("%d/%m/%Y %H:%M")
            testo = (
                f"#{riga['id']} · {nomi_azione.get(riga.get('action'), riga.get('action'))} · "
                f"appuntamento #{riga.get('appointment_id') or '—'} · "
                f"{riga.get('phone') or 'senza numero'} · {nomi_stato.get(stato, stato)} · {creato}"
            )
            if riga.get("message"):
                testo += f"\nMessaggio: {riga['message']}"
            if riga.get("last_error"):
                testo += f"\nDettaglio: {riga['last_error']}"
            elemento = QListWidgetItem(testo)
            elemento.setData(Qt.ItemDataRole.UserRole.value, int(riga["id"]))
            elemento.setData(Qt.ItemDataRole.UserRole.value + 1, stato)
            elenco.addItem(elemento)
        if not righe:
            elenco.addItem("Nessun messaggio in coda.")

        pulsanti = QHBoxLayout()
        riprova = QPushButton("Rimetti in attesa")
        conferma = QPushButton("Conferma già inviato")
        elimina = None
        if sys.platform == "darwin":
            elimina = QPushButton("Elimina dalla coda")
        chiudi = QPushButton("Chiudi")
        pulsanti.addWidget(riprova)
        pulsanti.addWidget(conferma)
        if elimina is not None:
            pulsanti.addWidget(elimina)
        if sys.platform != "darwin":
            collega = QPushButton("Collega WhatsApp Web")
            collega.clicked.connect(lambda: self._avvia_collegamento_whatsapp(dialogo))
            pulsanti.addWidget(collega)
        pulsanti.addStretch(1)
        pulsanti.addWidget(chiudi)
        layout.addLayout(pulsanti)

        def aggiorna_azioni():
            elemento = elenco.currentItem()
            stato = elemento.data(Qt.ItemDataRole.UserRole.value + 1) if elemento else ""
            risolvibile = stato in ("uncertain", "failed")
            riprova_subito = sys.platform == "darwin" and stato == "pending"
            riprova.setText("Riprova invio" if riprova_subito else "Rimetti in attesa")
            riprova.setEnabled(risolvibile or riprova_subito)
            conferma.setEnabled(risolvibile)
            if elimina is not None:
                elimina.setEnabled(stato == "pending")

        def risolvi(esito):
            elemento = elenco.currentItem()
            if elemento is None:
                return
            stato = elemento.data(Qt.ItemDataRole.UserRole.value + 1)
            if esito == "retry" and sys.platform == "darwin" and stato == "pending":
                dialogo.accept()
                self.richiedi_invio_coda_whatsapp()
                return
            id_messaggio = elemento.data(Qt.ItemDataRole.UserRole.value)
            if esito == "elimina":
                risposta = QMessageBox.warning(
                    dialogo,
                    "Elimina dalla coda",
                    "Il messaggio verrà tolto dalla coda e non sarà inviato. "
                    "Usalo solo per i messaggi di prova o per quelli che non servono più.\n"
                    "Vuoi eliminarlo?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if risposta != QMessageBox.Yes:
                    return
                try:
                    db.whatsapp_outbox_elimina(id_messaggio)
                except Exception as errore:
                    QMessageBox.critical(
                        dialogo, "Coda WhatsApp", f"Impossibile eliminare il messaggio:\n{errore}"
                    )
                    return
                dialogo.accept()
                return
            if esito == "retry":
                risposta = QMessageBox.warning(
                    dialogo,
                    "Conferma nuovo tentativo",
                    "Riprova solo se hai controllato WhatsApp e il messaggio non è presente. "
                    "Se WhatsApp lo aveva già accettato, potrebbe partire un duplicato. "
                    "Vuoi rimetterlo in attesa?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if risposta != QMessageBox.Yes:
                    return
            else:
                risposta = QMessageBox.question(
                    dialogo,
                    "Conferma invio",
                    "Hai controllato WhatsApp e confermi che questo messaggio è già partito?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if risposta != QMessageBox.Yes:
                    return
            try:
                db.whatsapp_outbox_risolvi(id_messaggio, esito)
            except Exception as errore:
                QMessageBox.critical(
                    dialogo, "Coda WhatsApp", f"Impossibile aggiornare il messaggio:\n{errore}"
                )
                return
            dialogo.accept()
            self.richiedi_invio_coda_whatsapp()

        elenco.currentItemChanged.connect(lambda *_: aggiorna_azioni())
        riprova.clicked.connect(lambda: risolvi("retry"))
        conferma.clicked.connect(lambda: risolvi("sent"))
        if elimina is not None:
            elimina.clicked.connect(lambda: risolvi("elimina"))
        chiudi.clicked.connect(dialogo.reject)
        aggiorna_azioni()
        dialogo.exec()

    def closeEvent(self, evento):
        """Completa l'operazione WhatsApp in corso prima di uscire."""
        self._chiusura_richiesta.set()
        self.timer_coda_whatsapp.stop()
        self._timer_riprova_coda_mac.stop()
        if self._coda_whatsapp_in_corso or self._collegamento_whatsapp_in_corso:
            self.btn_coda_whatsapp.setText("WhatsApp: chiusura in corso")
            evento.ignore()
            return
        evento.accept()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def showEvent(self, event):
        super().showEvent(event)
        self._aggiorna_logo()

    def _aggiorna_logo(self):
        """Le due immagini sono già piccole e uguali: si mostrano così, senza rimpicciolirle."""
        if not getattr(self, "_parti_logo", None):
            return
        for etichetta, percorso in self._parti_logo:
            pixmap = QPixmap(percorso)
            if pixmap.isNull():
                continue
            if pixmap.height() > 0:
                pixmap.setDevicePixelRatio(pixmap.height() / 32)
            etichetta.setPixmap(pixmap)
            misura = pixmap.deviceIndependentSize()
            etichetta.setFixedSize(max(1, round(misura.width())), max(1, round(misura.height())))

    def _mostra_scheda(self, indice):
        """Costruisce una scheda solo la prima volta che viene aperta."""
        if indice in self._schede_pronte:
            return
        self._schede_pronte.add(indice)
        if indice == 0:
            self.init_tab_appuntamenti()
        elif indice == 1:
            self.init_tab_pazienti()
        elif indice == 2:
            self.init_tab_cartella_cliente()
        elif indice == 3:
            self.init_tab_prodotti()
        else:
            return
        if indice != 3 and self._firma_elenco is not None:
            self.ridisegna_appuntamenti()

    def init_tab_appuntamenti(self):
        from appuntamenti.tabella_cliente import TabellaClienteWidget

        layout_principale = QVBoxLayout()
        self.tab_appuntamenti.setLayout(layout_principale)

        self.tabella_cliente = TabellaClienteWidget()
        self.tabella_cliente.richiedi_aggiornamento.connect(self.ridisegna_appuntamenti)

        if hasattr(self.tabella_cliente, "nuovo_appuntamento_richiesto"):
            self.tabella_cliente.nuovo_appuntamento_richiesto.connect(self._apri_da_pulsante)

        if hasattr(self.tabella_cliente, "segnale_slot_cliccato"):
            self.tabella_cliente.segnale_slot_cliccato.connect(self._apri_form_da_slot)

        layout_principale.addWidget(self.tabella_cliente, stretch=1)

    def _deseleziona_slot(self, operatore):
        tab = self.tabella_cliente.tab_per_operatore(operatore)
        tabella = getattr(tab, "table", None)
        if tabella is not None:
            tabella.clearSelection()

    def _apri_da_pulsante(self, operatore):
        data_str = self.tabella_cliente.data_operatore(operatore)
        self.apri_nuovo_appuntamento(operatore=operatore, data_str=data_str)

    def _apri_form_da_slot(self, operatore, ora_str):
        data_str = self.tabella_cliente.data_operatore(operatore)
        qdate = QDate.fromString(str(data_str or ""), "yyyy-MM-dd")
        if qdate.isValid() and qdate < QDate.currentDate():
            QMessageBox.warning(
                self, "Attenzione",
                "Non puoi aggiungere un appuntamento in un giorno precedente a oggi.",
            )
            self._deseleziona_slot(operatore)
            return
        ora = QTime.fromString(str(ora_str).strip()[:5], "HH:mm")
        if qdate == QDate.currentDate() and ora.isValid() and ora < QTime.currentTime():
            QMessageBox.warning(
                self, "Attenzione",
                "Non puoi aggiungere un appuntamento a un orario già passato.",
            )
            self._deseleziona_slot(operatore)
            return
        self.apri_nuovo_appuntamento(
            operatore=operatore,
            data_str=data_str,
            ora_str=ora_str,
        )
        self._deseleziona_slot(operatore)

    def apri_nuovo_appuntamento(self, operatore=None, data_str=None, ora_str=None):
        """Apre la finestra con il form del nuovo appuntamento."""
        from appuntamenti.nuovo_appuntamento import NuovoAppuntamentoWidget

        dialog = QDialog(self)
        dialog.setObjectName("dialogNuovoAppuntamento")
        dialog.setWindowTitle("➕ Nuovo Appuntamento")
        dialog.setFixedWidth(900)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.setAttribute(Qt.WA_QuitOnClose, False)
        if hasattr(style, "STYLE_DIALOG_NUOVO_APPUNTAMENTO"):
            dialog.setStyleSheet(style.STYLE_DIALOG_NUOVO_APPUNTAMENTO)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)

        form = NuovoAppuntamentoWidget(dialog)
        form.setMinimumWidth(880)
        form.appuntamento_salvato.connect(dialog.accept)
        layout.addWidget(form)

        if operatore:
            form.imposta_operatore_esterno(operatore)

        if data_str:
            qdate = QDate.fromString(str(data_str), "yyyy-MM-dd")
        else:
            qdate = QDate.currentDate()
        if qdate.isValid() and qdate < QDate.currentDate():
            qdate = QDate.currentDate()
        if qdate.isValid():
            form.imposta_data_esterna(qdate)
        if ora_str:
            form.imposta_orario_esterno(str(ora_str))

        self._dialoghi_aperti.append(form)
        form.destroyed.connect(lambda *_, f=form: self._rimuovi_form(f))
        if dialog.exec():
            self.richiedi_invio_coda_whatsapp()

    def _rimuovi_form(self, form):
        try:
            if hasattr(self, "_dialoghi_aperti") and form in self._dialoghi_aperti:
                self._dialoghi_aperti.remove(form)
        except Exception:
            pass

    def init_tab_pazienti(self):
        from clienti.tutti_pazienti import TuttiPazientiWidget

        layout = QVBoxLayout()
        self.tab_pazienti.setLayout(layout)
        self.tabella_pazienti = TuttiPazientiWidget()
        self.tabella_pazienti.richiedi_aggiornamento.connect(self.ridisegna_appuntamenti)
        layout.addWidget(self.tabella_pazienti)

    def init_tab_cartella_cliente(self):
        from clienti.cartella_cliente import CartellaClienteWidget

        layout = QVBoxLayout()
        self.tab_cartella_cliente.setLayout(layout)
        self.cartella_cliente_widget = CartellaClienteWidget()
        if hasattr(self.cartella_cliente_widget, "dati_richiesti_aggiornamento"):
            self.cartella_cliente_widget.dati_richiesti_aggiornamento.connect(self.ridisegna_appuntamenti)
        layout.addWidget(self.cartella_cliente_widget)

    def init_tab_prodotti(self):
        from prodotti.listino_prodotti import ListinoProdottiApp

        layout = QVBoxLayout()
        self.tab_prodotti.setLayout(layout)
        self.listino_prodotti_widget = ListinoProdottiApp()
        layout.addWidget(self.listino_prodotti_widget)

    def carica_appuntamenti(self):
        """Legge il database in background. La finestra resta utilizzabile."""
        if self._caricamento_in_corso:
            self._ricarica_in_coda = True
            return
        self._caricamento_in_corso = True
        self._ricarica_in_coda = False
        generazione = self._generazione

        def lavoro():
            try:
                dati = db.get_all_appuntamenti()
                errore = None
            except Exception as e:
                dati = None
                errore = str(e)
            self._avviso.pronti.emit(generazione, dati, errore)

        threading.Thread(target=lavoro, daemon=True).start()

    def _applica_caricamento(self, generazione, dati, errore):
        self._caricamento_in_corso = False
        in_coda = self._ricarica_in_coda
        self._ricarica_in_coda = False
        if generazione != self._generazione:
            if in_coda:
                self.carica_appuntamenti()
            return
        if errore:
            print(f"Errore aggiornamento dati: {errore}")
            if in_coda:
                self.carica_appuntamenti()
            return
        firma = _firma_elenco(dati)
        if firma == self._firma_elenco:
            if in_coda:
                self.carica_appuntamenti()
            return
        self._elenco_appuntamenti = list(dati or [])
        self._firma_elenco = firma
        self.ridisegna_appuntamenti()
        if in_coda:
            self.carica_appuntamenti()

    def ridisegna_appuntamenti(self):
        """Ridisegna le schermate già aperte, senza rileggere il database."""
        elenco = list(getattr(self, "_elenco_appuntamenti", []) or [])
        if getattr(self, "tabella_cliente", None) is not None:
            self.tabella_cliente.imposta_dati(elenco)
        if getattr(self, "tabella_pazienti", None) is not None:
            self.tabella_pazienti.imposta_dati(elenco)
        if getattr(self, "cartella_cliente_widget", None) is not None:
            self.cartella_cliente_widget.aggiorna_dati_automatico(elenco)
        for form in list(getattr(self, "_dialoghi_aperti", [])):
            if hasattr(form, "aggiorna_tutto"):
                form.aggiorna_tutto()

    def _segna_modifica_locale(self):
        self._generazione += 1

    def _ricorda_elenco(self):
        self._firma_elenco = _firma_elenco(self._elenco_appuntamenti)

    def unisci_appuntamento_locale(self, app, ridisegna=True):
        """Inserisce o aggiorna un solo appuntamento nell'elenco già caricato."""
        self._segna_modifica_locale()
        app_id = app.get("id")
        nuovo = []
        trovato = False
        for voce in getattr(self, "_elenco_appuntamenti", []) or []:
            if voce.get("id") == app_id:
                unito = dict(voce)
                unito.update(app)
                nuovo.append(unito)
                trovato = True
            else:
                nuovo.append(voce)
        if not trovato:
            base = {
                "note": "",
                "prezzi": None,
                "durata_minuti": 15,
                "promemoria_inviato": 0,
                "servizi_selezionati": None,
            }
            base.update(app)
            nuovo.append(base)
        self._elenco_appuntamenti = nuovo
        self._ricorda_elenco()
        if ridisegna:
            self.ridisegna_appuntamenti()

    def togli_appuntamenti_locali(self, ids, ridisegna=True):
        """Toglie dall'elenco solo gli appuntamenti indicati."""
        da_togliere = {id_app for id_app in ids if id_app is not None}
        if not da_togliere:
            return
        self._segna_modifica_locale()
        self._elenco_appuntamenti = [
            voce for voce in (getattr(self, "_elenco_appuntamenti", []) or [])
            if voce.get("id") not in da_togliere
        ]
        self._ricorda_elenco()
        if ridisegna:
            self.ridisegna_appuntamenti()

    def rinomina_appuntamenti_locali(self, nome_vecchio, telefono, nome_nuovo, ridisegna=True):
        """Cambia il nome della persona sull'elenco già caricato."""
        parole = tuple(sorted(parte.lower() for parte in str(nome_vecchio or "").split() if parte))
        if not parole:
            return
        self._segna_modifica_locale()
        cifre = "".join(carattere for carattere in str(telefono or "") if carattere.isdigit())
        nuovo_elenco = []
        for voce in getattr(self, "_elenco_appuntamenti", []) or []:
            parole_voce = tuple(sorted(parte.lower() for parte in str(voce.get("cliente") or "").split() if parte))
            cifre_voce = "".join(carattere for carattere in str(voce.get("telefono") or "") if carattere.isdigit())
            stesso_numero = (not cifre or not cifre_voce or cifre_voce.endswith(cifre) or cifre.endswith(cifre_voce))
            if parole_voce == parole and stesso_numero:
                copia = dict(voce)
                copia["cliente"] = nome_nuovo
                nuovo_elenco.append(copia)
            else:
                nuovo_elenco.append(voce)
        self._elenco_appuntamenti = nuovo_elenco
        self._ricorda_elenco()
        if ridisegna:
            self.ridisegna_appuntamenti()

    def nota_giorno_locale(self, nome, data_iso, testo, app_id=None, ridisegna=True):
        """Scrive la nota solo sull'appuntamento indicato, o su quelli di quel giorno."""
        self._segna_modifica_locale()
        parole = tuple(sorted(parte.lower() for parte in str(nome or "").split() if parte))
        giorno = str(data_iso or "")[:10]
        nuovo_elenco = []
        for voce in getattr(self, "_elenco_appuntamenti", []) or []:
            stesso = voce.get("id") == app_id if app_id else False
            if not app_id:
                parole_voce = tuple(sorted(parte.lower() for parte in str(voce.get("cliente") or "").split() if parte))
                stesso = parole_voce == parole and str(voce.get("data_appuntamento") or "")[:10] == giorno
            if stesso:
                copia = dict(voce)
                copia["note"] = testo or ""
                nuovo_elenco.append(copia)
            else:
                nuovo_elenco.append(voce)
        self._elenco_appuntamenti = nuovo_elenco
        self._ricorda_elenco()
        if ridisegna:
            self.ridisegna_appuntamenti()


def _icona_dock_mac(percorso):
    """Nel Dock compare il logo del salone, non l'icona di Python."""
    if sys.platform != "darwin" or not percorso or not os.path.isfile(percorso):
        return
    try:
        from AppKit import NSApplication, NSImage
        from Foundation import NSProcessInfo
    except Exception:
        return
    try:
        NSProcessInfo.processInfo().setProcessName_("10.5 Mario Ammirati")
        immagine = NSImage.alloc().initWithContentsOfFile_(os.path.abspath(percorso))
        if immagine is not None:
            NSApplication.sharedApplication().setApplicationIconImage_(immagine)
    except Exception:
        return


if __name__ == "__main__":
    if getattr(sys, "frozen", False):
        os.chdir(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable))))

    if "--promemoria-automatico" in sys.argv:
        from appuntamenti.promemoria_automatico import esegui

        raise SystemExit(esegui())

    try:
        from appuntamenti.promemoria_automatico import assicura_servizio

        assicura_servizio()
    except Exception:
        pass

    QLoggingCategory.setFilterRules("qt.qpa.mime=false\n")
    QApplication.setApplicationName("10.5 Mario Ammirati")
    QApplication.setOrganizationName("10.5 Mario Ammirati")
    app = QApplication(sys.argv)
    app.setApplicationDisplayName("10.5 - MARIO AMMIRATI")
    app.setQuitOnLastWindowClosed(False)
    style.installa_messaggi_come_windows()
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app._stile = style.StileComeWindows()
    app.setStyle(app._stile)
    app.setFont(QFont("Arial", 10))
    tavolozza = QPalette()
    tavolozza.setColor(QPalette.ColorRole.Window, QColor("#F6F1E8"))
    tavolozza.setColor(QPalette.ColorRole.WindowText, QColor("#3F382E"))
    tavolozza.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    tavolozza.setColor(QPalette.ColorRole.AlternateBase, QColor("#F6F1E8"))
    tavolozza.setColor(QPalette.ColorRole.Text, QColor("#3F382E"))
    tavolozza.setColor(QPalette.ColorRole.Button, QColor("#FFFFFF"))
    tavolozza.setColor(QPalette.ColorRole.ButtonText, QColor("#3F382E"))
    tavolozza.setColor(QPalette.ColorRole.Highlight, QColor("#F5EBD8"))
    tavolozza.setColor(QPalette.ColorRole.HighlightedText, QColor("#26221C"))
    app.setPalette(tavolozza)
    percorso_icona = risorsa("image", "logo_10.5.png")
    if not os.path.isfile(percorso_icona):
        percorso_icona = risorsa("image", "logo_10.5.jpg")
    icona = QIcon(percorso_icona)
    if not icona.isNull():
        app.setWindowIcon(icona)
        _icona_dock_mac(percorso_icona)
    if hasattr(style, "APP_STYLE"):
        app.setStyleSheet(style.APP_STYLE)

    db.prepara_in_background()

    from interfaccia.login import LoginWindow
    finestra_login = LoginWindow()
    principale = {"finestra": None}

    def prepara_principale():
        if principale["finestra"] is None:
            principale["finestra"] = MarioammiratiApp()

    def mostra_principale(utente):
        prepara_principale()
        window = principale["finestra"]
        window.utente_corrente = utente
        schermo = finestra_login.screen()
        if schermo is not None:
            window.create()
            finestra = window.windowHandle()
            if finestra is not None:
                finestra.setScreen(schermo)
            area = schermo.availableGeometry()
            if area.isValid():
                window.resize(min(1150, area.width()), min(700, area.height()))
                cornice = window.frameGeometry()
                cornice.moveCenter(area.center())
                window.move(cornice.topLeft())
        window.tabs.setCurrentIndex(0)
        window.showMaximized()
        window.raise_()
        window.activateWindow()

    finestra_login.accesso_riuscito.connect(mostra_principale)
    if finestra_login.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)
    if db.errore_avvio() is not None:
        if principale["finestra"] is not None:
            principale["finestra"].close()
        dettaglio = str(db.errore_avvio())
        if not config.ENV_TROVATO:
            dettaglio = (
                "Manca il file .env accanto al programma.\n"
                "Mettilo nella stessa cartella dell'applicazione "
                "(vedi .env.example).\n\n" + dettaglio
            )
        QMessageBox.critical(
            None,
            "Errore Database",
            "Impossibile preparare il database.\n\n"
            "Verifica che MySQL sia acceso e che la password nel file .env "
            "sia giusta.\n\n"
            f"Dettaglio: {dettaglio}",
        )
        sys.exit(1)

    window = principale["finestra"] or MarioammiratiApp()
    window.raise_()
    window.activateWindow()
    app.processEvents()
    window.carica_appuntamenti()

    def _chiudi_da_terminale(*_argomenti):
        window.close()

    signal.signal(signal.SIGINT, _chiudi_da_terminale)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _chiudi_da_terminale)
    sveglia = QTimer()
    sveglia.timeout.connect(lambda: None)
    sveglia.start(200)
    app._sveglia_terminale = sveglia

    sys.exit(app.exec())
