# barra_caricamento.py
"""Finestra di caricamento moderna, con lo stile del sito (crema · carbone · oro).

È la finestrella che compare ogni volta che l'app fa un'operazione lenta (invio
email, salvataggi): una card senza bordo con testo e barra che va da 0 a 100%.
Non si chiude da sola se aperta in modalità manuale, così chi la usa decide
quando l'utente può tornare a lavorare."""

import os
import time

from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QDialog, QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


class _LineaCaricamento(QWidget):
    """Pista sempre ovale: il riempimento non parte mai squadrato."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._valore = 0
        self._massimo = 100
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setRange(self, _minimo, massimo):
        self._massimo = max(1, int(massimo))
        self.update()

    def setValue(self, valore):
        self._valore = max(0, min(self._massimo, int(valore)))
        self.update()

    def value(self):
        return self._valore

    def setTextVisible(self, _visibile):
        pass

    def paintEvent(self, _evento):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rettangolo = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        raggio = rettangolo.height() / 2
        pista = QPainterPath()
        pista.addRoundedRect(rettangolo, raggio, raggio)
        painter.fillPath(pista, QColor("#F1E9DA"))
        if self._valore <= 0 or rettangolo.width() <= 0:
            return
        larghezza = rettangolo.width() * self._valore / self._massimo
        painter.setClipPath(pista)
        gradiente = QLinearGradient(rettangolo.topLeft(), rettangolo.topRight())
        gradiente.setColorAt(0, QColor("#C9A457"))
        gradiente.setColorAt(1, QColor("#8F6F2C"))
        painter.fillRect(
            QRectF(rettangolo.x(), rettangolo.y(), larghezza, rettangolo.height()),
            gradiente,
        )


class BarraCaricamento(QDialog):
    """Finestra modale con la barra che scorre da 0 a 100%.

    Due modi di uso:
    - automatica: parte, arriva al 100% e si chiude da sola;
    - manuale: il chiamante tiene la barra aperta con exec() mentre lavora,
      poi la chiude lui con accept() quando ha finito.
    In modalità manuale la percentuale segue l'invio vero: sale mentre i
    messaggi partono e arriva al 100% quando l'ultimo è stato inviato."""

    def __init__(self, parent=None, titolo="Invio in corso",
                 testo="Invio del messaggio su WhatsApp.",
                 durata_ms=3000, manuale=False, totale=1,
                 durata_scorrimento_ms=900):
        """Costruisce la card con titolo, testo, barra e percentuale, e avvia il timer."""
        super().__init__(parent)
        self.setWindowTitle(titolo)
        # In modalità manuale la finestra principale resta chiudibile con la X.
        self.setModal(not manuale)
        self.setFixedSize(480, 180)
        # Windows ridisegna male finestre Qt traslucide su alcuni schermi/DPI.
        # La card resta arrotondata, ma la finestra esterna è opaca su Windows.
        self.setWindowFlags(
            Qt.Dialog | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, os.name != "nt")
        if os.name == "nt":
            self.setAttribute(Qt.WA_StyledBackground, True)
            self.setStyleSheet(
                "QDialog { background-color: #FFFFFF; border: 1px solid #E4DCCB; "
                "border-radius: 16px; }"
            )
        self.setAttribute(Qt.WA_QuitOnClose, False)

        esterno = QVBoxLayout(self)
        esterno.setContentsMargins(2, 2, 2, 2)
        esterno.setSpacing(0)

        # Il bordo della card è solo quello dello stile, già al primo disegno.
        # Windows altrimenti ne aggiunge uno suo un attimo dopo l'apertura.
        card = QFrame()
        card.setObjectName("cardCaricamento")
        card.setFrameShape(QFrame.Shape.NoFrame)
        card.setAttribute(Qt.WA_StyledBackground, True)
        esterno.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(12)

        self.lbl_titolo = QLabel(titolo)
        self.lbl_titolo.setObjectName("lblTitoloCaricamento")
        self.lbl_titolo.setAlignment(Qt.AlignCenter)

        self.lbl_testo = QLabel(testo)
        self.lbl_testo.setObjectName("lblTestoCaricamento")
        self.lbl_testo.setAlignment(Qt.AlignCenter)
        self.lbl_testo.setWordWrap(True)

        self.prog = _LineaCaricamento()
        self.prog.setObjectName("progCaricamento")
        self.prog.setRange(0, 100)
        self.prog.setValue(0)
        self.prog.setTextVisible(False)

        self.lbl_percento = QLabel("0%")
        self.lbl_percento.setObjectName("lblPercentoCaricamento")
        self.lbl_percento.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.lbl_titolo)
        layout.addWidget(self.lbl_testo)
        layout.addSpacing(4)
        layout.addWidget(self.prog)
        layout.addWidget(self.lbl_percento)

        try:
            from core import style
            card.setStyleSheet(style.BARRA_CARICAMENTO_STYLE)
        except Exception:
            # Se style non c'è (lancio standalone) la resta comunque leggibile
            pass
        card.ensurePolished()
        self._senza_bordo_di_windows()

        self._manuale = manuale
        self._finito = False
        self._animazione_finita = False
        self._bloccata = False
        self._obiettivo = 0
        self._ultimo_passo = 0.0
        self._completo = False
        self._in_chiusura = False
        self._t0 = time.time()
        self._ritmo = 0.04
        self._durata_fissata = False
        self._fase = None
        self._fase_t0 = 0.0
        self._fase_da = 0.0
        self._fase_fino = 0.0
        self._fase_attesi = 1.0
        self._punti_rimasti = 97
        self._meta_raggiunta = 0
        self._meta_fluida = 1.0
        self._ritmo_fluido = 0.0
        self._ritmo_t = 0.0
        self._lotto_da = 0
        self._lotto_a = 97
        # Un punto percentuale alla volta, sia a mano sia col timer.
        self._passo = 0
        self._totale = 100
        if manuale:
            self.prog.setRange(0, 100)
            self.prog.setValue(0)
            self.lbl_percento.setText("0%")
            self._timer = None
        else:
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._avanza)
            self._timer.start(max(1, int(durata_ms / self._totale)))

    def show(self):
        """Mostra la barra al centro della finestra, anche sul Mac."""
        self._t0 = time.time()
        self._ultimo_passo = self._t0
        if self._manuale and not self._bloccata and self.prog.value() == 0:
            self._mostra(1)
        super().show()
        self._centra_sulla_finestra()

    def showEvent(self, evento):
        super().showEvent(evento)
        self._senza_bordo_di_windows()
        self._centra_sulla_finestra()

    def _centra_sulla_finestra(self):
        """Sul Mac una finestra senza bordo nasce in alto a sinistra. Qui resta al centro."""
        from PySide6.QtWidgets import QApplication

        finestra = self.parentWidget()
        while finestra is not None and finestra.parentWidget() is not None:
            finestra = finestra.parentWidget()
        if finestra is not None and finestra.isVisible():
            area = finestra.frameGeometry()
        else:
            schermo = QApplication.primaryScreen()
            if schermo is None:
                return
            area = schermo.availableGeometry()
        if area.width() <= 0 or area.height() <= 0:
            return
        self.move(
            area.x() + max(0, (area.width() - self.width()) // 2),
            area.y() + max(0, (area.height() - self.height()) // 2),
        )

    def _senza_bordo_di_windows(self):
        """Evita il bordo sottile che Windows disegna dopo l'apertura."""
        try:
            import ctypes
            hwnd = int(self.winId())
            colore = ctypes.c_int(0xFFFFFFFE)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 34, ctypes.byref(colore), ctypes.sizeof(colore)
            )
        except Exception:
            pass

    def blocca(self):
        """Errore di invio: la barra resta ferma e non sale più."""
        self._bloccata = True

    def segui_durata(self, secondi):
        """Compatibilità: il ritmo lo decidono i passaggi dell'invio."""
        del secondi
        self.prepara_messaggio(0, 1)

    def _quote_invio(self):
        """Tempi del messaggio intero, dal controllo fino al salvataggio."""
        return (
            ("controllo", 3.0),
            ("scrittura", 1.2),
            ("pulsante", 0.9),
            ("invio", 1.1),
            ("verifica", 2.6),
            ("salvataggio", 0.7),
        )

    def prepara_messaggio(self, indice, totale):
        """Questo messaggio occupa la sua parte, dal primo istante fino al 100."""
        totale = max(1, int(totale))
        indice = max(0, min(int(indice), totale - 1))
        self._lotto_da = 100.0 * indice / totale
        self._lotto_a = 100.0 * (indice + 1) / totale
        self._t0 = time.time()
        self._fase = None
        self._fase_t0 = self._t0
        self._meta_fluida = 1.0
        self._ritmo_fluido = 0.0
        self._ritmo_t = self._t0
        self._durata_fissata = True
        self.inizia_fase("controllo")

    def inizia_fase(self, nome):
        """Segna dove siamo. Il tempo che resta ridisegna tutta la barra."""
        if self._fase == nome:
            return
        if nome not in {voce[0] for voce in self._quote_invio()}:
            return
        self._fase = nome
        self._fase_t0 = time.time()

    def _secondi_rimasti(self):
        """Quanto manca ancora, in base al passaggio in corso e a quelli dopo."""
        quote = self._quote_invio()
        rimanente = 0.0
        dopo = self._fase is None
        for nome, attesi in quote:
            if nome == self._fase:
                dopo = True
                passato = max(0.0, time.time() - self._fase_t0)
                rimanente += max(0.2, attesi - passato)
            elif dopo:
                rimanente += attesi
        return max(0.2, rimanente)

    def _meta_grezza(self):
        if self._completo:
            return 100.0
        if self._in_chiusura:
            return 99.0
        trascorso = max(0.0, time.time() - self._t0)
        totale = trascorso + self._secondi_rimasti()
        if totale <= 0:
            return float(self._lotto_da)
        fatto = min(1.0, trascorso / totale)
        meta = self._lotto_da + fatto * (self._lotto_a - self._lotto_da)
        if self._lotto_a >= 100:
            meta = min(99.0, meta)
        return max(1.0, meta)

    def _meta_percento(self):
        """La meta non torna indietro: così un cambio di passaggio non ferma la barra."""
        grezza = self._meta_grezza()
        if grezza > self._meta_fluida:
            self._meta_fluida = grezza
        return self._meta_fluida

    def _ritmo_corrente(self):
        """Secondi fra un punto e il successivo. Cambia piano, così la barra non scatta."""
        ora = time.time()
        trascorso = max(0.0, ora - self._t0)
        ideale = (trascorso + self._secondi_rimasti()) / 99.0
        ideale = max(0.05, min(0.15, ideale))
        if self._ritmo_fluido <= 0:
            self._ritmo_fluido = ideale
            self._ritmo_t = ora
            return self._ritmo_fluido
        dt = max(0.0, ora - self._ritmo_t)
        self._ritmo_t = ora
        # Se l'invio dura di più, il passo si allunga in fretta. Se dura di meno, accelera piano.
        if ideale > self._ritmo_fluido:
            quota = min(0.4, dt / 0.4)
        else:
            quota = min(0.12, dt / 1.1)
        self._ritmo_fluido += (ideale - self._ritmo_fluido) * quota
        return self._ritmo_fluido

    def imposta(self, frazione):
        """I passaggi comandano. La frazione non fa saltare la barra."""
        del frazione
        if not self._manuale or self._bloccata:
            return
        self._un_punto()

    def imposta_frazione(self, frazione):
        """Segue il progresso misurato dell'invio senza anticiparne il completamento."""
        if not self._manuale or self._bloccata or self._completo:
            return
        try:
            frazione = max(0.0, min(1.0, float(frazione)))
        except (TypeError, ValueError):
            return
        obiettivo = self._lotto_da + frazione * (self._lotto_a - self._lotto_da)
        if self._lotto_a >= 100:
            obiettivo = min(99.0, obiettivo)
        valore = max(self.prog.value(), int(obiettivo))
        if valore > self.prog.value():
            self._mostra(valore)

    def _un_punto(self):
        """Un solo punto, a intervalli regolari. Non si ferma in attesa della meta."""
        if self._bloccata or self._completo:
            return
        ora = time.time()
        if self.prog.value() <= 0:
            self._ultimo_passo = ora
            self._mostra(1)
            return
        if self.prog.value() >= 99:
            return
        ritmo = self._ritmo_corrente()
        if ora - self._ultimo_passo < ritmo:
            return
        self._ultimo_passo = ora
        self._mostra(self.prog.value() + 1)

    def _mostra(self, valore):
        valore = max(0, min(100, int(valore)))
        if self._completo:
            tetto = 100
        elif self._in_chiusura:
            tetto = 99
        else:
            tetto = 99
        valore = min(tetto, valore)
        self.prog.setValue(valore)
        self.lbl_percento.setText(f"{valore}%")
        if valore >= 100:
            self._animazione_finita = True
        self.prog.repaint()
        self.lbl_percento.repaint()
        self.repaint()

    def scorri(self, secondi):
        """Durante l'attesa vera del messaggio, un punto alla volta, col ritmo dell'invio."""
        if not self._manuale or self._bloccata or secondi <= 0:
            return
        fine = time.time() + secondi
        while time.time() < fine:
            if self._bloccata:
                return
            self._un_punto()
            resta = fine - time.time()
            if resta <= 0:
                return
            time.sleep(min(0.016, resta))

    def durante(self, funzione):
        """Esegue un lavoro lungo e intanto la barra continua con lo stesso ritmo."""
        import threading

        esito = {}

        def lavoro():
            try:
                esito["valore"] = funzione()
            except Exception as errore:
                esito["errore"] = errore

        filo = threading.Thread(target=lavoro, daemon=True)
        filo.start()
        self.inizia_fase("salvataggio")
        limite = time.time() + 20
        while filo.is_alive() and time.time() < limite:
            self.scorri(max(0.02, self._ritmo_corrente()))
        filo.join(0.5)
        if "errore" in esito:
            raise esito["errore"]
        return esito.get("valore")

    def aggiorna(self, avanzamenti=0, testo_perc=None):
        """Aggiorna il testo e, se indicato, la percentuale già raggiunta."""
        if not self._manuale:
            return
        if testo_perc and self.prog.value() >= 99:
            self.lbl_testo.setText(testo_perc)
        if avanzamenti:
            self.imposta(avanzamenti)
        else:
            from PySide6.QtWidgets import QApplication
            QApplication.processEvents()

    def completa(self, testo=None):
        """La scritta esce al 99%. Il 100% è il caricamento finito, con lo stesso ritmo dell'invio."""
        if not self._manuale or self._bloccata:
            return
        self._in_chiusura = True
        self._obiettivo = 99
        from PySide6.QtWidgets import QApplication
        while self.prog.value() < 99:
            self._mostra(self.prog.value() + 1)
            QApplication.processEvents()
            if self.prog.value() < 99:
                time.sleep(min(0.04, max(0.028, self._ritmo_fluido or 0.04)))
        if testo:
            self.lbl_testo.setText(testo)
            self.lbl_testo.repaint()
            self.repaint()
            QApplication.processEvents()
        self._completo = True
        self._obiettivo = 100
        self._mostra(100)
        QApplication.processEvents()
        time.sleep(0.12)

    def aspetta_scorrimento(self, limite_ms=4000):
        """Compatibilità: il completamento vero è completa(), che mette il 100%."""
        del limite_ms
        if not self._completo:
            self.completa()

    def _avanza(self):
        """Un punto percentuale. Al 100% la barra si ferma."""
        self._passo += 1
        valore = min(100, self._passo)
        self.prog.setValue(valore)
        self.lbl_percento.setText(f"{valore}%")
        if self._passo >= self._totale:
            self._timer.stop()
            self._animazione_finita = True
            if not self._manuale:
                self.accept()
