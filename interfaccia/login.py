"""Accesso e registrazione, nello stesso stile della card di Studio Planamente."""
import os
import re
import smtplib
import threading
import time
from email.message import EmailMessage

from core import db
from core import style
from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QWindow
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_CARBONE = style.COLOR_CHARCOAL
_ORO = style.COLOR_ACCENT
_ORO_SCURO = style.COLOR_ACCENT_DEEP
_CREMA = style.COLOR_CREAM
_BIANCO = style.COLOR_PANEL
_BORDO = style.COLOR_BORDER
_MUTO = style.COLOR_TEXT_MUTED
_ROSA_ERRORE = "#B4543C"
_VERDE_OK = "#2E7D32"

_QSS_CARD = f"""
    QFrame#cardLogin {{
        background-color: {_BIANCO};
        border: 1px solid {_BORDO};
        border-radius: 20px;
    }}
"""

_QSS_LABEL_CAMPO = f"""
    QLabel {{
        background: transparent; border: none;
        color: {style.COLOR_TEXT}; font-weight: bold; font-size: 9pt;
    }}
"""

_STILI_INPUT = style.STYLE_LINE_EDIT + """
    QLineEdit {
        padding: 9px 14px;
        font-size: 11pt;
    }
"""

_QSS_PILLS = f"""
    QFrame#pillContainer {{
        background-color: {_CREMA};
        border-radius: 18px;
    }}
"""

_QSS_PILL = f"""
    QPushButton {{
        background: transparent; border: none; border-radius: 16px;
        padding: 9px 0; font-weight: bold; font-size: 10pt;
        color: {_MUTO};
    }}
    QPushButton:hover {{ color: {_CARBONE}; }}
    QPushButton:checked {{
        background-color: {_CARBONE}; color: {_BIANCO};
    }}
"""

_QSS_BTN_PRIMARIO = f"""
    QPushButton {{
        background-color: {_CARBONE}; color: {_BIANCO};
        border: none; border-radius: 12px; padding: 14px 20px;
        font-weight: bold; font-size: 12pt;
    }}
    QPushButton:hover {{ background-color: {_ORO}; }}
    QPushButton:pressed {{ background-color: {_ORO_SCURO}; }}
"""

_QSS_LABEL_ERRORE = f"""
    QLabel {{
        background: transparent; border: none;
        color: {_ROSA_ERRORE}; font-size: 9pt; font-weight: bold;
    }}
"""

_QSS_LABEL_OK = f"""
    QLabel {{
        background: transparent; border: none;
        color: {_VERDE_OK}; font-size: 9pt; font-weight: bold;
    }}
"""

_QSS_LABEL_LINK = f"""
    QLabel {{
        background: transparent; border: none;
        color: {_MUTO}; font-size: 10pt;
    }}
    QLabel a {{ color: {_ORO_SCURO}; text-decoration: none; }}
"""

_QSS_BTN_INDIETRO = f"""
    QPushButton {{
        background: transparent; border: none;
        color: {_CARBONE}; font-size: 13pt; font-weight: bold;
        padding: 0 8px; text-align: left;
    }}
    QPushButton:hover {{ color: {_ORO_SCURO}; }}
"""

from core.percorsi import risorsa

_SPUNTA = risorsa("image", "spunta_bianca.png").replace("\\", "/")

_QSS_CHECKBOX = f"""
    QCheckBox {{
        background: transparent; border: none;
        color: #000000;
    }}
    QCheckBox::indicator {{
        width: 15px; height: 15px;
        border: 1px solid {_BORDO}; border-radius: 5px;
        background: {_BIANCO};
    }}
    QCheckBox::indicator:hover {{ border-color: {_ORO}; }}
    QCheckBox::indicator:checked {{
        background-color: {_ORO}; border-color: {_ORO};
        image: url({_SPUNTA});
    }}
"""


def _pixmap_logo(altezza=110):
    base = risorsa("image")
    app = QApplication.instance()
    ratio = (app.devicePixelRatio() if app else 1.0) or 1.0
    for nome in ("logo_10.5.png", "logo_10.5.jpg"):
        percorso = os.path.join(base, nome)
        if not os.path.exists(percorso):
            continue
        pix = QPixmap(percorso)
        if pix.isNull():
            continue
        scalato = pix.scaledToHeight(int(altezza * ratio), Qt.SmoothTransformation)
        scalato.setDevicePixelRatio(ratio)
        return scalato
    return None


def _invia_email_reset(destinatario, codice):
    sender = os.getenv("EMAIL_SENDER", "").strip()
    password = os.getenv("EMAIL_PASSWORD", "").strip()
    if not sender or not password:
        raise RuntimeError("email_non_configurata")
    host = os.getenv("EMAIL_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("EMAIL_SMTP_PORT", "587"))
    user = os.getenv("EMAIL_SMTP_USERNAME", sender).strip() or sender
    messaggio = EmailMessage()
    messaggio["Subject"] = "Recupero password 10.5 Mario Ammirati"
    messaggio["From"] = sender
    messaggio["To"] = destinatario
    messaggio.set_content(
        "Le è stato richiesto il recupero della password per l'area riservata "
        "di 10.5 Mario Ammirati.\n\n"
        f"  Codice di verifica:  {codice}\n\n"
        "Il codice è valido per 15 minuti ed è utilizzabile una sola volta.\n"
        "Apri l'applicazione, clicca su \"Password dimenticata?\", inserisci "
        "la tua email e questo codice, poi scegli la nuova password.\n\n"
        "Se non è stato Lei a richiedere il recupero, ignori questo messaggio.\n"
    )
    with smtplib.SMTP(host, port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(user, password)
        smtp.send_message(messaggio)


class LoginWindow(QDialog):
    """Card di accesso e registrazione mostrata prima della finestra principale."""

    accesso_riuscito = Signal(dict)
    reset_inviato = Signal(str)
    reset_fallito = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("10.5 - MARIO AMMIRATI")
        self.setWindowFlags(
            Qt.Window
            | Qt.CustomizeWindowHint
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint
        )
        self.setMinimumSize(480, 640)
        self.resize(1100, 760)
        self.setWindowState(Qt.WindowMaximized)
        self._adattando = False
        self._pronto = False
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"QDialog {{ background-color: {_CREMA}; }}")
        self.utente = None
        self._reset_email = ""
        self._reset_codice = ""
        self.reset_inviato.connect(self._reset_inviato_ok)
        self.reset_fallito.connect(self._reset_inviato_errore)
        applicazione = QApplication.instance()
        if applicazione is not None:
            applicazione.installEventFilter(self)

        layout_esterno = QVBoxLayout(self)
        layout_esterno.setContentsMargins(26, 26, 26, 26)
        layout_esterno.setSpacing(0)

        card = QFrame()
        card.setObjectName("cardLogin")
        card.setStyleSheet(_QSS_CARD)
        self.card = card
        self._adatta_e_centra()
        layout_esterno.addWidget(card, 0, Qt.AlignCenter)

        ombra = QGraphicsDropShadowEffect(card)
        ombra.setBlurRadius(46)
        ombra.setOffset(0, 12)
        ombra.setColor(QColor(0, 0, 0, int(0.32 * 255)))
        card.setGraphicsEffect(ombra)

        lay_card = QVBoxLayout(card)
        lay_card.setContentsMargins(36, 28, 36, 22)
        lay_card.setSpacing(0)
        lay_card.addStretch(1)

        blocco_logo = QWidget()
        blocco_logo.setStyleSheet("background: transparent; border: none;")
        lay_logo = QVBoxLayout(blocco_logo)
        lay_logo.setContentsMargins(0, 0, 0, 0)
        lay_logo.setSpacing(10)
        pix_logo = _pixmap_logo()
        lbl_logo = QLabel()
        lbl_logo.setAlignment(Qt.AlignCenter)
        lbl_logo.setStyleSheet("background: transparent; border: none;")
        if pix_logo is not None:
            lbl_logo.setPixmap(pix_logo)
        else:
            lbl_logo.setText("10.5 MARIO AMMIRATI")
            lbl_logo.setStyleSheet(
                f"color: {_CARBONE}; font-family: Georgia; font-size: 22pt;"
                " font-weight: bold; background: transparent; border: none;"
            )
        lay_logo.addWidget(lbl_logo)
        lbl_titolo = QLabel("Accedi alla tua area personale")
        lbl_titolo.setAlignment(Qt.AlignCenter)
        lbl_titolo.setStyleSheet(
            f"color: {_MUTO}; font-size: 10pt; background: transparent; border: none;"
        )
        lay_logo.addWidget(lbl_titolo)
        lay_card.addWidget(blocco_logo)
        lay_card.addStretch(1)

        contenitore_pill = QFrame()
        contenitore_pill.setObjectName("pillContainer")
        contenitore_pill.setStyleSheet(_QSS_PILLS)
        self.contenitore_pill = contenitore_pill
        lay_pill = QHBoxLayout(contenitore_pill)
        lay_pill.setContentsMargins(3, 3, 3, 3)
        lay_pill.setSpacing(3)
        self.btn_accedi = QPushButton("Accedi")
        self.btn_registrati = QPushButton("Registrati")
        for bottone in (self.btn_accedi, self.btn_registrati):
            bottone.setCheckable(True)
            bottone.setCursor(Qt.PointingHandCursor)
            bottone.setStyleSheet(_QSS_PILL)
            bottone.setFixedHeight(34)
            lay_pill.addWidget(bottone)
        self.btn_accedi.setChecked(True)
        gruppo = QButtonGroup(self)
        gruppo.setExclusive(True)
        gruppo.addButton(self.btn_accedi)
        gruppo.addButton(self.btn_registrati)
        self.btn_accedi.clicked.connect(lambda: self._cambia_pagina(0))
        self.btn_registrati.clicked.connect(lambda: self._cambia_pagina(1))
        lay_card.addWidget(contenitore_pill)
        lay_card.addStretch(1)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._costruisci_pagina_login())
        self.stack.addWidget(self._costruisci_pagina_registrazione())
        self.stack.addWidget(self._costruisci_pagina_recupero())
        self.stack.addWidget(self._costruisci_pagina_nuova_password())
        self.stack.setCurrentIndex(0)
        lay_card.addWidget(self.stack, 1)
        lay_card.addStretch(1)

        self.lbl_link = QLabel()
        self.lbl_link.setTextFormat(Qt.RichText)
        self.lbl_link.setStyleSheet(_QSS_LABEL_LINK)
        self.lbl_link.setAlignment(Qt.AlignCenter)
        self.lbl_link.linkActivated.connect(self._cambia_pagina_da_link)
        lay_card.addWidget(self.lbl_link)
        self._aggiorna_link()

    def _costruisci_pagina_login(self):
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(5)
        self.input_login_username = self._campo(lay, "USERNAME", "Il tuo username")
        contenitore, self.input_login_password = self._campo_password(
            "PASSWORD", "La tua password"
        )
        lay.addWidget(contenitore)
        lay.addWidget(self._check_mostra_password(self.input_login_password), 0, Qt.AlignLeft)
        lbl_dimenticata = QLabel("<a href='recupera'>Password dimenticata?</a>")
        lbl_dimenticata.setTextFormat(Qt.RichText)
        lbl_dimenticata.setStyleSheet(_QSS_LABEL_LINK)
        lbl_dimenticata.setAlignment(Qt.AlignRight)
        lbl_dimenticata.linkActivated.connect(self._vai_al_recupero)
        lay.addWidget(lbl_dimenticata)
        self.lbl_errore_login = QLabel(" ")
        self.lbl_errore_login.setStyleSheet(_QSS_LABEL_ERRORE)
        self.lbl_errore_login.setWordWrap(True)
        lay.addWidget(self.lbl_errore_login)
        btn = QPushButton("Accedi  →")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(_QSS_BTN_PRIMARIO)
        btn.clicked.connect(self._esegui_login)
        lay.addWidget(btn)
        lay.addStretch(1)
        self.input_login_username.returnPressed.connect(self._esegui_login)
        self.input_login_password.returnPressed.connect(self._esegui_login)
        return pagina

    def _costruisci_pagina_registrazione(self):
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(5)
        self.input_reg_username = self._campo(lay, "USERNAME", "Scegli un username")
        self.input_reg_email = self._campo(lay, "EMAIL", "La tua email")
        contenitore, self.input_reg_password = self._campo_password(
            "PASSWORD", "Crea una password"
        )
        lay.addWidget(contenitore)
        lay.addWidget(self._check_mostra_password(self.input_reg_password), 0, Qt.AlignLeft)
        self.lbl_errore_reg = QLabel(" ")
        self.lbl_errore_reg.setStyleSheet(_QSS_LABEL_ERRORE)
        self.lbl_errore_reg.setWordWrap(True)
        lay.addWidget(self.lbl_errore_reg)
        btn = QPushButton("Crea account  ✓")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(_QSS_BTN_PRIMARIO)
        btn.clicked.connect(self._esegui_registrazione)
        lay.addWidget(btn)
        lay.addStretch(1)
        for campo in (
            self.input_reg_username,
            self.input_reg_email,
            self.input_reg_password,
        ):
            campo.returnPressed.connect(self._esegui_registrazione)
        return pagina

    def _costruisci_pagina_recupero(self):
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        lay.addLayout(self._riga_indietro())
        intro = QLabel("Inserisci la tua email: ti invieremo un codice di recupero.")
        intro.setStyleSheet(_QSS_LABEL_LINK)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.input_reset_email = self._campo(lay, "EMAIL", "La tua email registrata")
        self.btn_invia_codice = QPushButton("Invia codice via email  ✉")
        self.btn_invia_codice.setCursor(Qt.PointingHandCursor)
        self.btn_invia_codice.setStyleSheet(_QSS_BTN_PRIMARIO)
        self.btn_invia_codice.clicked.connect(self._invia_codice_reset)
        lay.addWidget(self.btn_invia_codice)
        self.lbl_stato_reset = QLabel(" ")
        self.lbl_stato_reset.setStyleSheet(_QSS_LABEL_OK)
        self.lbl_stato_reset.setWordWrap(True)
        lay.addWidget(self.lbl_stato_reset)
        self.input_reset_codice = self._campo(
            lay, "CODICE RICEVUTO", "Il codice a 6 cifre ricevuto via email"
        )
        self.lbl_errore_reset = QLabel(" ")
        self.lbl_errore_reset.setStyleSheet(_QSS_LABEL_ERRORE)
        self.lbl_errore_reset.setWordWrap(True)
        lay.addWidget(self.lbl_errore_reset)
        btn = QPushButton("Reimposta password  →")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(_QSS_BTN_PRIMARIO)
        btn.clicked.connect(self._verifica_codice_reset)
        lay.addWidget(btn)
        lay.addStretch(1)
        self.input_reset_email.returnPressed.connect(self._invia_codice_reset)
        self.input_reset_codice.returnPressed.connect(self._verifica_codice_reset)
        return pagina

    def _costruisci_pagina_nuova_password(self):
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        lay.addLayout(self._riga_indietro())
        intro = QLabel("Scegli la nuova password per il tuo account.")
        intro.setStyleSheet(_QSS_LABEL_LINK)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        cont_nuova, self.input_nuova_password = self._campo_password(
            "NUOVA PASSWORD", "Inserisci la nuova password"
        )
        cont_conferma, self.input_conferma_password = self._campo_password(
            "CONFERMA PASSWORD", "Ripeti la nuova password"
        )
        lay.addWidget(cont_nuova)
        lay.addWidget(cont_conferma)
        check = QCheckBox("Mostra password")
        check.setCursor(Qt.PointingHandCursor)
        check.setStyleSheet(_QSS_CHECKBOX)
        check.toggled.connect(self._mostra_nuove_password)
        lay.addWidget(check, 0, Qt.AlignLeft)
        self.lbl_errore_nuova = QLabel(" ")
        self.lbl_errore_nuova.setStyleSheet(_QSS_LABEL_ERRORE)
        self.lbl_errore_nuova.setWordWrap(True)
        lay.addWidget(self.lbl_errore_nuova)
        btn = QPushButton("Salva nuova password  ✓")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(_QSS_BTN_PRIMARIO)
        btn.clicked.connect(self._esegui_reset_password)
        lay.addWidget(btn)
        lay.addStretch(1)
        self.input_nuova_password.returnPressed.connect(self._esegui_reset_password)
        self.input_conferma_password.returnPressed.connect(self._esegui_reset_password)
        return pagina

    def _campo(self, layout, etichetta, placeholder):
        lbl = QLabel(etichetta)
        lbl.setStyleSheet(_QSS_LABEL_CAMPO)
        layout.addWidget(lbl)
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setStyleSheet(_STILI_INPUT)
        edit.setFixedHeight(44)
        layout.addWidget(edit)
        return edit

    def _campo_password(self, etichetta, placeholder):
        lbl = QLabel(etichetta)
        lbl.setStyleSheet(_QSS_LABEL_CAMPO)
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setEchoMode(QLineEdit.Password)
        edit.setStyleSheet(_STILI_INPUT)
        edit.setFixedHeight(44)
        contenitore = QWidget()
        contenitore.setStyleSheet("background: transparent; border: none;")
        lay = QVBoxLayout(contenitore)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        lay.addWidget(lbl)
        lay.addWidget(edit)
        return contenitore, edit

    def _check_mostra_password(self, edit_password):
        check = QCheckBox("Mostra password")
        check.setCursor(Qt.PointingHandCursor)
        check.setStyleSheet(_QSS_CHECKBOX)
        check.toggled.connect(
            lambda vis: edit_password.setEchoMode(
                QLineEdit.Normal if vis else QLineEdit.Password
            )
        )
        return check

    def _mostra_nuove_password(self, visibile):
        modo = QLineEdit.Normal if visibile else QLineEdit.Password
        self.input_nuova_password.setEchoMode(modo)
        self.input_conferma_password.setEchoMode(modo)

    def _cambia_pagina(self, indice):
        self.stack.setCurrentIndex(indice)
        self.contenitore_pill.setVisible(indice < 2)
        if indice == 0:
            self.btn_accedi.setChecked(True)
        elif indice == 1:
            self.btn_registrati.setChecked(True)
        self._aggiorna_link()
        campi = (
            self.input_login_username,
            self.input_reg_username,
            self.input_reset_email,
            self.input_nuova_password,
        )
        QTimer.singleShot(0, campi[indice].setFocus)

    def _cambia_pagina_da_link(self, _=None):
        self._cambia_pagina(1 if self.stack.currentIndex() == 0 else 0)

    def _aggiorna_link(self):
        if self.stack.currentIndex() == 0:
            testo = (
                "Non hai ancora un account? "
                "<a href='registrati' style='font-weight:bold;'>Registrati</a>"
            )
        else:
            testo = (
                "Hai già un account? "
                "<a href='accedi' style='font-weight:bold;'>Accedi</a>"
            )
        self.lbl_link.setText(testo)
        self.lbl_link.setVisible(self.stack.currentIndex() < 2)

    def _riga_indietro(self):
        riga = QHBoxLayout()
        riga.setContentsMargins(0, 0, 0, 2)
        btn = QPushButton("←  Indietro")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(_QSS_BTN_INDIETRO)
        btn.setFixedHeight(32)
        btn.clicked.connect(self._torna_indietro)
        riga.addWidget(btn, 0, Qt.AlignLeft)
        riga.addStretch(1)
        return riga

    def _torna_indietro(self, _=None):
        indice = self.stack.currentIndex()
        if indice == 3:
            self._cambia_pagina(2)
            return True
        if indice == 2:
            self._cambia_pagina(0)
            return True
        return False

    def _evento_sulla_finestra(self, oggetto):
        if isinstance(oggetto, QWidget):
            return oggetto is self or self.isAncestorOf(oggetto)
        if isinstance(oggetto, QWindow):
            finestra = self.windowHandle()
            return finestra is not None and oggetto is finestra
        return False

    def eventFilter(self, oggetto, evento):
        if (
            hasattr(self, "stack")
            and evento.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease)
            and evento.button() == Qt.MouseButton.BackButton
            and self._evento_sulla_finestra(oggetto)
        ):
            if evento.type() == QEvent.Type.MouseButtonRelease:
                self._torna_indietro()
            return True
        return super().eventFilter(oggetto, evento)

    def closeEvent(self, evento):
        applicazione = QApplication.instance()
        if applicazione is not None:
            applicazione.removeEventFilter(self)
        super().closeEvent(evento)

    def _vai_al_recupero(self, _=None):
        self.input_reset_email.clear()
        self.input_reset_codice.clear()
        self._setta_errore(self.lbl_errore_reset, "")
        self._setta_errore(self.lbl_stato_reset, "")
        self._cambia_pagina(2)

    def _valida_email(self, email):
        return bool(_RE_EMAIL.match(email.strip()))

    def _setta_errore(self, label, messaggio, ok=False):
        if not messaggio:
            label.setStyleSheet(_QSS_LABEL_ERRORE)
            label.setText(" ")
            return
        label.setStyleSheet(_QSS_LABEL_OK if ok else _QSS_LABEL_ERRORE)
        label.setText(messaggio)

    def _entra(self, utente):
        self.utente = utente
        self.accesso_riuscito.emit(utente)
        self.accept()

    def _attendi_database(self, label, riprova):
        """Se il database non è ancora pronto, riprova da solo senza bloccare la finestra."""
        if not db.database_pronto():
            self._setta_errore(label, "Connessione in corso...")
            self._riprova_db = (label, riprova)
            if not getattr(self, "_attesa_db", False):
                self._attesa_db = True
                QTimer.singleShot(150, self._riprova_database)
            return False
        self._attesa_db = False
        if db.errore_avvio() is not None:
            self._setta_errore(label, "Database non raggiungibile. Riprova tra un attimo.")
            return False
        if label.text().strip() == "Connessione in corso...":
            self._setta_errore(label, "")
        return True

    def _riprova_database(self):
        self._attesa_db = False
        coppia = getattr(self, "_riprova_db", None)
        self._riprova_db = None
        if coppia and self.isVisible():
            coppia[1]()

    def _esegui_login(self):
        if not self._attendi_database(self.lbl_errore_login, self._esegui_login):
            return
        username = self.input_login_username.text().strip()
        password = self.input_login_password.text()
        errori = []
        if not username:
            errori.append("Username: campo obbligatorio.")
        if not password:
            errori.append("Password: campo obbligatorio.")
        if errori:
            self._setta_errore(self.lbl_errore_login, "\n".join(errori))
            return
        esito, utente = db.verifica_login(username, password)
        if esito == "username":
            self._setta_errore(self.lbl_errore_login, "Username non registrato.")
            return
        if esito == "password":
            self._setta_errore(self.lbl_errore_login, "Password errata.")
            return
        if esito != "ok" or utente is None:
            self._setta_errore(self.lbl_errore_login, "Username o password non corretti.")
            return
        self._setta_errore(self.lbl_errore_login, "")
        self._entra(utente)

    def _esegui_registrazione(self):
        if not self._attendi_database(self.lbl_errore_reg, self._esegui_registrazione):
            return
        username = self.input_reg_username.text().strip()
        email = self.input_reg_email.text().strip()
        password = self.input_reg_password.text()
        if not username or not email or not password:
            self._setta_errore(self.lbl_errore_reg, "Compila tutti i campi.")
            return
        if not self._valida_email(email):
            self._setta_errore(self.lbl_errore_reg, "Inserisci un'email valida.")
            return
        if len(password) < 6:
            self._setta_errore(self.lbl_errore_reg, "La password deve avere almeno 6 caratteri.")
            return
        errore, utente = db.registra_utente(username, email, password)
        if errore:
            self._setta_errore(self.lbl_errore_reg, errore)
            return
        self._setta_errore(self.lbl_errore_reg, "")
        self._entra(utente)

    def _invia_codice_reset(self):
        email = self.input_reset_email.text().strip()
        self._setta_errore(self.lbl_errore_reset, "")
        self._setta_errore(self.lbl_stato_reset, "")
        if not email:
            self._setta_errore(self.lbl_errore_reset, "Inserisci la tua email.")
            return
        if not self._valida_email(email):
            self._setta_errore(self.lbl_errore_reset, "Inserisci un'email valida.")
            return
        self.btn_invia_codice.setEnabled(False)
        self.btn_invia_codice.setText("Invio in corso...")
        threading.Thread(
            target=self._lavoro_invio_codice, args=(email,), daemon=True
        ).start()

    def _lavoro_invio_codice(self, email):
        try:
            while not db.database_pronto():
                time.sleep(0.05)
            if db.errore_avvio() is not None:
                self.reset_fallito.emit("database")
                return
            codice = db.crea_codice_reset(email)
            if codice is None:
                self.reset_fallito.emit("email")
                return
            _invia_email_reset(email, codice)
            self.reset_inviato.emit(email)
        except Exception as ex:
            self.reset_fallito.emit(str(ex))

    def _reset_inviato_ok(self, email):
        self.btn_invia_codice.setEnabled(True)
        self.btn_invia_codice.setText("Invia codice via email  ✉")
        self._setta_errore(
            self.lbl_stato_reset,
            f"Codice inviato a {email}. Controlla la tua casella di posta.",
            ok=True,
        )

    def _reset_inviato_errore(self, dettaglio):
        self.btn_invia_codice.setEnabled(True)
        self.btn_invia_codice.setText("Invia codice via email  ✉")
        if dettaglio == "email":
            self._setta_errore(self.lbl_errore_reset, "Email non registrata.")
        elif dettaglio == "database":
            self._setta_errore(self.lbl_errore_reset, "Database non raggiungibile. Riprova tra un attimo.")
        elif dettaglio == "email_non_configurata":
            self._setta_errore(
                self.lbl_errore_reset,
                "L'invio email non è configurato. Contatta il salone.",
            )
        else:
            self._setta_errore(
                self.lbl_errore_reset,
                "Invio email fallito. Verifica la connessione e riprova.",
            )

    def _verifica_codice_reset(self):
        if not self._attendi_database(self.lbl_errore_reset, self._verifica_codice_reset):
            return
        email = self.input_reset_email.text().strip()
        codice = self.input_reset_codice.text().strip()
        errori = []
        if not email:
            errori.append("Email: campo obbligatorio.")
        if not codice:
            errori.append("Codice: campo obbligatorio.")
        if errori:
            self._setta_errore(self.lbl_errore_reset, "\n".join(errori))
            return
        if not db.verifica_codice_reset(email, codice):
            self._setta_errore(
                self.lbl_errore_reset,
                "Codice errato o scaduto. Richiedine uno nuovo.",
            )
            return
        self._reset_email = email
        self._reset_codice = codice
        self.input_nuova_password.clear()
        self.input_conferma_password.clear()
        self._setta_errore(self.lbl_errore_nuova, "")
        self._cambia_pagina(3)

    def _esegui_reset_password(self):
        if not self._attendi_database(self.lbl_errore_nuova, self._esegui_reset_password):
            return
        nuova = self.input_nuova_password.text()
        conferma = self.input_conferma_password.text()
        errori = []
        if not nuova:
            errori.append("Nuova password: campo obbligatorio.")
        if not conferma:
            errori.append("Conferma password: campo obbligatorio.")
        if errori:
            self._setta_errore(self.lbl_errore_nuova, "\n".join(errori))
            return
        if nuova != conferma:
            self._setta_errore(self.lbl_errore_nuova, "Le due password non coincidono.")
            return
        if len(nuova) < 6:
            self._setta_errore(
                self.lbl_errore_nuova, "La password deve avere almeno 6 caratteri."
            )
            return
        errore = db.resetta_password(self._reset_email, self._reset_codice, nuova)
        if errore:
            self._setta_errore(self.lbl_errore_nuova, errore)
            return
        self.input_login_username.clear()
        self.input_login_password.clear()
        self._cambia_pagina(0)
        self._setta_errore(
            self.lbl_errore_login,
            "Password aggiornata con successo. Ora puoi accedere.",
            ok=True,
        )

    def _schermo_attuale(self):
        finestra = self.windowHandle()
        if finestra is not None and finestra.screen() is not None:
            return finestra.screen()
        return QApplication.primaryScreen()

    def _adatta_e_centra(self):
        card = getattr(self, "card", None)
        if card is None:
            return
        schermo = self._schermo_attuale()
        area = schermo.availableGeometry() if schermo is not None else None
        limite_l = self.width() if self.width() > 200 else 1100
        limite_a = self.height() if self.height() > 200 else 760
        if area is not None and area.isValid():
            limite_l = min(limite_l, area.width())
            limite_a = min(limite_a, area.height())
        misura_l = min(560, max(360, limite_l - 52))
        misura_a = min(780, max(420, limite_a - 52))
        if card.width() != misura_l or card.height() != misura_a:
            card.setFixedSize(misura_l, misura_a)

    def _collega_schermo(self):
        finestra = self.windowHandle()
        if finestra is None or getattr(self, "_schermo_collegato", False):
            return
        finestra.screenChanged.connect(self._su_cambio_schermo)
        self._schermo_collegato = True

    def _su_cambio_schermo(self, schermo):
        if self._adattando or not self._pronto or schermo is None:
            return
        self._adatta_e_centra()
        if self.isMaximized():
            self._adattando = True
            QTimer.singleShot(0, lambda: self._riempi_schermo(schermo))

    def _riempi_schermo(self, schermo):
        try:
            if schermo is None:
                return
            self.showNormal()
            area = schermo.availableGeometry()
            if area.isValid():
                self.resize(min(1100, area.width() - 40), min(760, area.height() - 40))
                cornice = self.frameGeometry()
                cornice.moveCenter(area.center())
                self.move(cornice.topLeft())
            self.showMaximized()
        finally:
            self._adattando = False
            self._adatta_e_centra()

    def _pronta_per_credenziali(self):
        """Il cursore è già nello username: si può scrivere appena la finestra compare."""
        if not hasattr(self, "input_login_username"):
            return
        if self.stack.currentIndex() != 0:
            return
        self.raise_()
        self.activateWindow()
        self.input_login_username.setEnabled(True)
        self.input_login_password.setEnabled(True)
        self.input_login_username.setFocus(Qt.FocusReason.OtherFocusReason)

    def show(self):
        """Si apre già a schermo intero: niente passaggio dalla misura ridotta."""
        if self._pronto:
            super().show()
            self._pronta_per_credenziali()
            return
        self._pronto = True
        schermo = QApplication.primaryScreen()
        area = schermo.availableGeometry() if schermo is not None else None
        if area is not None and area.isValid():
            self.setGeometry(area)
        self.setAttribute(Qt.WA_DontShowOnScreen, True)
        super().showMaximized()
        self.setAttribute(Qt.WA_DontShowOnScreen, False)
        super().show()
        self._pronta_per_credenziali()

    def showEvent(self, evento):
        super().showEvent(evento)
        self._collega_schermo()
        self._adatta_e_centra()
        self._pronta_per_credenziali()

    def changeEvent(self, evento):
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.WindowStateChange:
            self._adatta_e_centra()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._adatta_e_centra()

    def paintEvent(self, _evento):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(_CREMA))
        painter.end()
