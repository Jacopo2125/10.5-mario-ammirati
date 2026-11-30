import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QProxyStyle, QStyle

_TEMA_QSS_BASE = """
    QMessageBox {
        background-color: #FFFFFF;
    }
    QMessageBox QLabel {
        color: #3F382E;
        font-size: 11pt;
        background: transparent;
    }
"""

_QSS_BTN_SOLIDO = """
    QPushButton#{obj} {{
        background-color: #26221C;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 14px 26px;
        font-weight: bold;
        font-size: 11pt;
    }}
    QPushButton#{obj}:hover {{ background-color: #B08D3E; }}
    QPushButton#{obj}:pressed {{ background-color: #8F6F2C; }}
"""

_QSS_BTN_BIANCO = """
    QPushButton#{obj} {{
        background-color: #FFFFFF;
        color: #3F382E;
        border: 1px solid #D8CDB8;
        border-radius: 8px;
        padding: 14px 26px;
        font-weight: bold;
        font-size: 11pt;
    }}
    QPushButton#{obj}:hover {{ background-color: #F6F1E8; border-color: #B08D3E; }}
    QPushButton#{obj}:pressed {{ background-color: #EDE5D6; }}
"""


def applica_tema_dialog(box):
    """Colori crema, carbone e oro sui pulsanti di un QMessageBox."""
    from PySide6.QtWidgets import QMessageBox
    from PySide6.QtCore import QSize
    box.setObjectName("dialogTema")
    box.setMinimumSize(QSize(560, 300))
    qss = _TEMA_QSS_BASE
    for i, btn in enumerate(box.buttons()):
        btn.setObjectName(f"btnMsg{i}")
        ruolo = box.buttonRole(btn)
        if ruolo in (QMessageBox.ButtonRole.AcceptRole, QMessageBox.ButtonRole.YesRole):
            qss += _QSS_BTN_SOLIDO.format(obj=f"btnMsg{i}")
        else:
            qss += _QSS_BTN_BIANCO.format(obj=f"btnMsg{i}")
    box.setStyleSheet(qss)


def nuovo_messaggio(parent=None):
    """Finestra di avviso libera, anche sul Mac: non scende dal titolo come un foglio."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox

    if sys.platform != "darwin":
        return QMessageBox(parent)

    class _Messaggio(QMessageBox):
        def showEvent(self, evento):
            super().showEvent(evento)
            finestra = parent.window() if parent is not None and hasattr(parent, "window") else parent
            if finestra is None or not finestra.isVisible():
                return
            area = finestra.frameGeometry()
            self.move(
                area.x() + max(0, (area.width() - self.width()) // 2),
                area.y() + max(0, (area.height() - self.height()) // 2),
            )

    box = _Messaggio(None)
    box.setWindowModality(Qt.ApplicationModal)
    box.setWindowFlag(Qt.WindowType.Sheet, False)
    return box


def installa_messaggi_come_windows():
    """Gli avvisi statici sul Mac restano finestre, come su Windows."""
    if sys.platform != "darwin":
        return
    from PySide6.QtWidgets import QMessageBox

    def avvolgi(icona):
        def mostra(
            parent,
            titolo,
            testo,
            buttons=QMessageBox.StandardButton.Ok,
            defaultButton=QMessageBox.StandardButton.NoButton,
        ):
            box = nuovo_messaggio(parent)
            box.setIcon(icona)
            box.setWindowTitle(titolo)
            box.setText(testo)
            box.setStandardButtons(buttons)
            if int(defaultButton) != int(QMessageBox.StandardButton.NoButton):
                box.setDefaultButton(defaultButton)
            return box.exec()

        return mostra

    try:
        QMessageBox.information = staticmethod(avvolgi(QMessageBox.Icon.Information))
        QMessageBox.warning = staticmethod(avvolgi(QMessageBox.Icon.Warning))
        QMessageBox.critical = staticmethod(avvolgi(QMessageBox.Icon.Critical))
        QMessageBox.question = staticmethod(avvolgi(QMessageBox.Icon.Question))
    except Exception:
        return

# ==============================================================================
# FONT DEFINITIONS
# ==============================================================================
FONT_TITLE = QFont("Arial", 18)
FONT_TITLE.setWeight(QFont.Weight.Bold)

FONT_HEADER_CAL = QFont("Arial", 16)
FONT_HEADER_CAL.setWeight(QFont.Weight.Bold)

FONT_DAY_NUMBER = QFont("Arial", 18)
FONT_DAY_NUMBER.setWeight(QFont.Weight.Bold)

FONT_DAY_NAME = QFont("Arial", 12)
FONT_DAY_NAME.setWeight(QFont.Weight.Bold)

FONT_FORM = QFont("Arial", 12)
FONT_FORM.setWeight(QFont.Weight.Bold)

FONT_INPUT = QFont("Arial", 14)
FONT_TABELLA_AGENDA = QFont("Arial", 16)
FONT_SERVIZI = QFont("Arial", 12)

FONT_BUTTON = QFont("Arial", 12)
FONT_BUTTON.setWeight(QFont.Weight.Bold)


class StileComeWindows(QProxyStyle):
    """Lo stesso disegno di Windows, anche sul Mac."""

    def __init__(self):
        super().__init__("Fusion")

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ScrollBar_Transient:
            return 0
        if hint == QStyle.StyleHint.SH_DialogButtonLayout:
            from PySide6.QtWidgets import QDialogButtonBox

            return QDialogButtonBox.ButtonLayout.WinLayout.value
        return super().styleHint(hint, option, widget, returnData)

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PixelMetric.PM_MenuScrollerHeight:
            return 0
        if metric == QStyle.PixelMetric.PM_ScrollView_ScrollBarOverlap:
            return 0
        return super().pixelMetric(metric, option, widget)

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_MenuScroller:
            return
        super().drawControl(element, option, painter, widget)

COLOR_ACCENT        = "#B08D3E"
COLOR_ACCENT_BRIGHT = "#C9A457"
COLOR_ACCENT_DEEP   = "#8F6F2C"
COLOR_CHARCOAL      = "#26221C"
COLOR_CREAM         = "#F6F1E8"
COLOR_PANEL         = "#FFFFFF"
COLOR_BORDER        = "#E4DCCB"
COLOR_TEXT          = "#3F382E"
COLOR_TEXT_MUTED    = "#8A7F6D"
COLOR_BLUSH         = "#EBCFC0"
COLOR_BLUSH_TEXT    = "#6B3F2E"
COLOR_SAGE          = "#E3E9DA"
COLOR_SAGE_TEXT     = "#46583A"
COLOR_GOLD_TINT     = "#F5EBD8"


def colora_colonna_numeri(tabella):
    """La colonna dei numeri di riga usa il crema dell'app, non il grigio di sistema."""
    from PySide6.QtGui import QColor, QPalette

    intestazione = tabella.verticalHeader()
    intestazione._stile = StileComeWindows()
    intestazione.setStyle(intestazione._stile)
    intestazione.setStyleSheet("""
        QHeaderView {
            background-color: #F6F1E8;
            color: #3F382E;
            border: none;
        }
        QHeaderView::section {
            background-color: #F6F1E8;
            color: #3F382E;
            border: none;
            border-bottom: 1px solid #E4DCCB;
            border-right: 1px solid #E4DCCB;
            padding: 2px;
            font-family: Arial;
        }
    """)
    crema = QColor("#F6F1E8")
    testo = QColor("#3F382E")
    tavolozza = intestazione.palette()
    for ruolo in (
        QPalette.ColorRole.Button,
        QPalette.ColorRole.Window,
        QPalette.ColorRole.Base,
        QPalette.ColorRole.AlternateBase,
    ):
        tavolozza.setColor(ruolo, crema)
    tavolozza.setColor(QPalette.ColorRole.ButtonText, testo)
    tavolozza.setColor(QPalette.ColorRole.Text, testo)
    tavolozza.setColor(QPalette.ColorRole.WindowText, testo)
    intestazione.setPalette(tavolozza)
    intestazione.setAutoFillBackground(True)

APP_STYLE = f"""
    QWidget {{
        font-family: Arial;
    }}
    QMainWindow, QDialog {{
        background-color: {COLOR_CREAM};
    }}
    QWidget#centralRoot {{
        background-color: {COLOR_CREAM};
    }}
    QScrollBar:vertical {{
        background: {COLOR_CREAM}; width: 10px; margin: 0; border: none;
    }}
    QScrollBar::groove:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: {COLOR_CREAM}; border: none;
    }}
    QScrollBar::handle:vertical {{
        background: {COLOR_ACCENT}; border-radius: 5px; min-height: 30px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px; background: {COLOR_CREAM}; border: none;
    }}
    QScrollBar:horizontal {{
        background: {COLOR_CREAM}; height: 10px; margin: 0; border: none;
    }}
    QScrollBar::groove:horizontal, QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: {COLOR_CREAM}; border: none;
    }}
    QScrollBar::handle:horizontal {{
        background: {COLOR_ACCENT}; border-radius: 5px; min-width: 30px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px; background: {COLOR_CREAM}; border: none;
    }}
    QMessageBox {{
        background-color: #FFFFFF;
    }}
    QMessageBox QLabel {{
        color: #3F382E;
        font-size: 11pt;
        background: transparent;
    }}
    QMessageBox QPushButton {{
        background-color: #FFFFFF;
        color: #3F382E;
        border: 1px solid #D8CDB8;
        border-radius: 8px;
        padding: 10px 18px;
        font-weight: bold;
        min-width: 90px;
    }}
    QMessageBox QPushButton:hover {{
        background-color: #F6F1E8;
        border-color: #B08D3E;
    }}
    QMessageBox QPushButton:default {{
        background-color: #26221C;
        color: #FFFFFF;
        border: none;
    }}
    QMessageBox QPushButton:default:hover {{
        background-color: #B08D3E;
    }}
    QToolTip {{
        color: #26221C;
        background-color: #FFFDF8;
        border: 1px solid #C9A457;
        padding: 6px 8px;
    }}
"""

STYLE_LINE_EDIT = """
    QLineEdit {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 10px 14px;
        color: #2E2923;
    }
    QLineEdit:focus {
        border: 2px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QLineEdit:disabled {
        background-color: #F2EDE2;
        color: #A79C87;
    }
"""

STYLE_BTN_UPLOAD = """
    QPushButton {
        background-color: #B08D3E;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 12px 20px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #C9A457; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""

STYLE_CONTAINER_DETTAGLIO = """
    QFrame#ProductCard {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 12px;
    }
"""

# Template HTML per l'intestazione e la cronologia delle note
HTML_INTESTAZIONE_PAZIENTE = "📂 Paziente: <span style='color: {color};'>{nome}</span>"

HTML_NOTA_ELEMENTO = (
    "<div style='margin-bottom: 10px;'>"
    "📅 <b>{data}</b><br>"
    "<span style='margin-left: 15px; display: block;'>{testo}</span>"
    "</div>"
    "<hr style='border: 0; border-top: 1px solid {border_color}; margin: 6px 0;'>"
)

HTML_NESSUNA_NOTA = "<i>Nessuna nota o storico registrato per questo cliente.</i>"

# --- STILE PULSANTE AGGIUNGI NOTA (+) ---
STYLE_BTN_AGGIUNGI_NOTA = """
    QPushButton {
        background-color: #B08D3E;
        color: #FFFFFF;
        font-weight: bold;
        font-size: 32px;
        border-radius: 25px;
        border: none;
    }
    QPushButton:hover { background-color: #C9A457; }
    QPushButton:pressed { background-color: #8F6F2C; }
    QPushButton:disabled {
        background-color: #E4DCCB;
        color: #A79C87;
    }
"""

STYLE_BTN_SALVA = """
    QPushButton {
        background-color: #26221C;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #B08D3E; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""
STYLE_BTN_CONFERMA = """
    QPushButton {
        background-color: #B08D3E;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #C9A457; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""
STYLE_BTN_ANNULLA = """
    QPushButton {
        background-color: #FFFFFF;
        color: #3F382E;
        border: 1px solid #D8CDB8;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #F6F1E8; border-color: #B08D3E; }
    QPushButton:pressed { background-color: #EDE5D6; }
"""

# --- Stile per la Barra delle Schede (QTabWidget / QTabBar) ---
TAB_WIDGET_STYLE = """
    QTabWidget::pane {
        border: 1px solid #E4DCCB;
        background-color: #FFFFFF;
        border-bottom-left-radius: 10px;
        border-bottom-right-radius: 10px;
    }

    QTabBar::tab {
        background-color: #EDE5D6;
        color: #6B6152;
        padding: 12px 22px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        margin-right: 4px;
    }

    QTabBar::tab:hover {
        background-color: #E2D5BC;
        color: #26221C;
    }

    QTabBar::tab:selected {
        background-color: #FFFFFF;
        color: #26221C;
        font-weight: bold;
        border: 1px solid #E4DCCB;
        border-bottom: 3px solid #B08D3E;
    }
"""
# --- Stile Tabella (Sfondo selezioni in Celestino Chiaro) ---
TABELLA_STYLE = """
    QTableWidget {
        background-color: #FFFFFF;
        gridline-color: #EFE9DD;
        selection-background-color: #FFFFFF;
        selection-color: #26221C;
        alternate-background-color: #FBF8F1;
    }

    QTableWidget::item {
        padding: 4px 6px;
    }

    QTableWidget::item:hover {
        background-color: #F7F2E8;
        color: #26221C;
    }

    QTableWidget::item:selected {
        background-color: #FFFFFF;
        color: #26221C;
    }
    QHeaderView::section {
        background-color: #F6F1E8;
        color: #3F382E;
        border: none;
        border-right: 1px solid #E4DCCB;
        border-bottom: 1px solid #E4DCCB;
        padding: 6px;
        font-family: Arial;
        font-weight: bold;
    }
    QTableCornerButton::section {
        background-color: #F6F1E8;
        border: none;
    }
    QScrollBar:vertical {
        background: #F6F1E8; width: 10px; margin: 0; border: none;
    }
    QScrollBar::handle:vertical {
        background: #B08D3E; border-radius: 5px; min-height: 30px;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #F6F1E8; }
"""

# Container del Calendario
SETTIMANA_WIDGET_STYLE = """
    QFrame {
        background-color: #FFFFFF;
        border-radius: 12px;
        border: 1px solid #E4DCCB;
    }
"""

LBL_MESE_ANNO_STYLE = "color: #8F6F2C; border: none; font-size: 18px; font-weight: bold;"

# Bottone "Tutti gli appuntamenti"
BTN_RESET_FILTRO_STYLE = """
    QPushButton {
        background-color: #8A7F6D;
        color: white;
        border-radius: 8px;
        padding: 8px 14px;
        border: none;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #A19480; }
    QPushButton:pressed { background-color: #6E6353; }
"""

BTN_SALVA_STYLE = """
    QPushButton {
        background-color: #26221C;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #B08D3E; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""

BTN_MODIFICA_STYLE = """
    QPushButton {
        background-color: #0D6EFD;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #3D8BFD; }
    QPushButton:pressed { background-color: #0A58CA; }
"""

BTN_ELIMINA_STYLE = """
    QPushButton {
        background-color: #B4543C;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #C96A52; }
    QPushButton:pressed { background-color: #983A26; }
"""
BTN_MESSAGGIO_STYLE = """
    QPushButton {
        background-color: #5B7A5B;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #6E9370; }
    QPushButton:pressed { background-color: #466147; }
"""

BTN_DRIVE_STYLE = """
    QPushButton {
        background-color: #5B7A5B;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #6E9370; }
    QPushButton:pressed { background-color: #466147; }
"""

NAV_BTN_STYLE = """
    QPushButton {
        background-color: #F0E7D3;
        color: #8F6F2C;
        border-radius: 16px;
        border: none;
    }
    QPushButton:hover { background-color: #E2D5BC; }
    QPushButton:pressed { background-color: #D5C49F; }
"""

DAY_BTN_SELECTED_STYLE = """
    QPushButton {
        background-color: #B08D3E;
        border-radius: 16px;
        border: none;
    }
"""
DAY_TEXT_SELECTED_STYLE = "color: #FFFFFF; background: transparent; border: none; font-weight: bold;"

DAY_BTN_NORMAL_STYLE = """
    QPushButton {
        background-color: #F2EBDB;
        border-radius: 16px;
        border: none;
    }
    QPushButton:hover { background-color: #E6DAC1; }
"""
STYLE_LINE_EDIT = """
    QLineEdit {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 10px 14px;
        color: #2E2923;
    }
    QLineEdit:focus {
        border: 2px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QLineEdit:disabled {
        background-color: #F2EDE2;
        color: #A79C87;
    }
"""

STYLE_SPLITTER = """
    QSplitter::handle {
        background-color: transparent;
        width: 0px;
    }
"""

STYLE_TABLE_PAZIENTI = """
    QTableWidget {
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        background-color: #FFFFFF;
        gridline-color: #F6F1E8;
        outline: none;
    }
    QTableWidget::item {
        padding: 8px;
        border: none;
        border-bottom: 1px solid #F6F1E8;
    }
    QTableWidget::item:selected, QTableWidget::item:focus {
        background-color: #8F6F2C;
        color: #FFFFFF;
        border: none;
        outline: none;
    }
    QHeaderView::section {
        background-color: #F6F1E8;
        padding: 8px;
        border: none;
        font-weight: bold;
        color: #3F382E;
        font-family: 'Arial';
    }
    QTableCornerButton::section {
        background-color: #F6F1E8;
        border: none;
    }
    QScrollBar:vertical {
        background: #F6F1E8; width: 10px; margin: 0; border: none;
    }
    QScrollBar::handle:vertical {
        background: #B08D3E; border-radius: 5px; min-height: 30px;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #F6F1E8; }
"""

STYLE_CONTAINER_DETTAGLIO = """
    QFrame {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 12px;
        padding: 8px;
    }
"""

STYLE_TEXT_EDIT_NOTA = """
    QTextEdit {
        background-color: #F7F2E8;
        border: none;
        border-radius: 10px;
        padding: 10px;
        color: #3F382E;
    }
"""
# --- STILI PER DIALOGO SELEZIONE SERVIZI ---

STYLE_SERVIZIO_CARD_OFF = """
    QFrame#ServizioCard {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 12px;
    }
    QFrame#ServizioCard:hover {
        border: 1px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QToolTip {
        color: #26221C;
        background-color: #FFFDF8;
        border: 1px solid #C9A457;
        padding: 6px 8px;
    }
"""

STYLE_SERVIZIO_CARD_ON = """
    QFrame#ServizioCard {
        background-color: #F5EBD8;
        border: 2px solid #B08D3E;
        border-radius: 12px;
    }
    QToolTip {
        color: #26221C;
        background-color: #FFFDF8;
        border: 1px solid #C9A457;
        padding: 6px 8px;
    }
"""

STYLE_LABEL_NOME_SERVIZIO = """
    QLabel {
        font-weight: 600;
        color: #26221C;
        background-color: transparent;
        border: none;
    }
"""

STYLE_LABEL_EURO = """
    QLabel {
        font-weight: 600;
        color: #8A7F6D;
        background-color: transparent;
        border: none;
    }
"""

STYLE_INPUT_PREZZO = """
    QLineEdit {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 6px;
        padding: 3px 6px;
        font-weight: 600;
        color: #26221C;
    }
    QLineEdit:focus {
        border: 1px solid #B08D3E;
        background-color: #FFFDF8;
    }
"""

STYLE_SCROLL_AREA_SERVIZI = """
    QScrollArea { border: none; background-color: transparent; }
    QScrollBar:vertical { background: #F6F1E8; width: 8px; border-radius: 4px; }
    QScrollBar::handle:vertical { background: #B08D3E; border-radius: 4px; }
"""

STYLE_LABEL_CATEGORIA = "font-size: 12px; font-weight: bold; color: #8A7F6D; margin-top: 4px;"
STYLE_LABEL_CATEGORIA_DONNA = "font-size: 12px; font-weight: bold; color: #8A7F6D; margin-top: 12px;"
STYLE_HEADER_LABEL = "font-size: 16px; font-weight: bold; color: #26221C;"

STYLE_RIGHT_FRAME = """
    QFrame {
        background-color: #F6F1E8;
        border: 1px solid #E4DCCB;
        border-radius: 12px;
    }
"""

STYLE_RIEPILOGO_TITLE = "font-size: 15px; font-weight: bold; color: #26221C; border: none; background: transparent;"

STYLE_LIST_RIEPILOGO = """
    QListWidget {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 8px;
        padding: 6px;
        font-size: 13px;
        color: #3F382E;
    }
"""

STYLE_LABEL_TOTALE = """
    QLabel {
        font-size: 18px;
        font-weight: bold;
        color: #8F6F2C;
        background-color: transparent;
        border: none;
        margin-top: 6px;
    }
"""


STYLE_LABEL_TITOLO = "color: #26221C;"
STYLE_LABEL_ELENCO = "font-weight: bold; color: #3F382E;"
STYLE_LABEL_INTESTAZIONE = "font-weight: bold; color: #26221C;"

DAY_TEXT_NORMAL_STYLE = "color: #3F382E; background: transparent; border: none;"

CALENDAR_NUOVO_APPUNTAMENTO_STYLE = """
    /* --- Calendario con il tema del sito (crema · carbone · oro) --- */
    QCalendarWidget QWidget {
        alternate-background-color: #FFFFFF;
    }
    /* Barra di navigazione (mese + anno + freccia del menu) colorata oro */
    QCalendarWidget QWidget#qt_calendar_navigationbar {
        background-color: #B08D3E;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
    }
    QCalendarWidget QToolButton {
        color: #FFFFFF;
        background-color: transparent;
        border: none;
        border-radius: 6px;
        padding: 6px 10px;
        font-weight: bold;
        font-size: 11pt;
        icon-size: 22px 22px;
    }
    QCalendarWidget QToolButton:hover {
        background-color: #C9A457;
    }
    QCalendarWidget QToolButton:pressed {
        background-color: #8F6F2C;
    }
    /* Nasconde la freccina del menù accanto al nome dell'anno */
    QCalendarWidget QToolButton::menu-indicator {
        image: none;
        width: 0px;
    }
    /* Anno scelto dalla tendina a scomparsa */
    QCalendarWidget QSpinBox {
        background-color: #FFFFFF;
        color: #26221C;
        border: 1px solid #D8CDB8;
        border-radius: 6px;
        padding: 2px 6px;
        selection-background-color: #B08D3E;
        selection-color: #FFFFFF;
    }
    QCalendarWidget QMenu {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 6px;
        padding: 4px;
    }
    QCalendarWidget QMenu::item {
        padding: 6px 12px;
        color: #3F382E;
        border-radius: 4px;
    }
    QCalendarWidget QMenu::item:selected {
        background-color: #E6DAC1;
        color: #26221C;
    }
    /* Griglia dei giorni: selezione oro, bordo arrotondato in basso */
    QCalendarWidget QAbstractItemView:enabled {
        background-color: #FFFFFF;
        color: #3F382E;
        selection-background-color: #B08D3E;
        selection-color: #FFFFFF;
        outline: none;
        border: 1px solid #E4DCCB;
        border-bottom-left-radius: 10px;
        border-bottom-right-radius: 10px;
    }
    /* Date fuori mese: grigio acceso per far capire che non sono selezionabili */
    QCalendarWidget QAbstractItemView:disabled {
        color: #B7AC98;
    }
    QCalendarWidget QHeaderView::section {
        background-color: #F6F1E8;
        color: #8F6F2C;
        border: none;
        padding: 6px;
        font-weight: bold;
    }
    QCalendarWidget QTableView {
        selection-background-color: #B08D3E;
        selection-color: #FFFFFF;
    }
    QMenu.AnnoMenu {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 6px;
        padding: 4px;
    }
    QMenu.AnnoMenu QListWidget {
        background: transparent;
        border: none;
        outline: none;
        font-size: 13pt;
    }
    QMenu.AnnoMenu QListWidget::item {
        padding: 6px 12px;
        color: #3F382E;
        border-radius: 4px;
    }
    QMenu.AnnoMenu QListWidget::item:hover {
        background-color: #F4EBD8;
        color: #26221C;
    }
    QMenu.AnnoMenu QListWidget::item:selected {
        background-color: #E6DAC1;
        color: #26221C;
    }
"""


# Finestra "Nuovo Appuntamento": stesso tema di Studio Planamente (crema, carbone, oro).
BTN_CONFERMA = """
    QPushButton {
        background-color: #B08D3E;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #C9A457; color: #FFFFFF; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""

STYLE_BTN_SALVA_NUOVO = """
    QPushButton {
        background-color: #26221C;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 16px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #B08D3E; color: #FFFFFF; }
    QPushButton:pressed { background-color: #8F6F2C; }
"""

STYLE_DIALOG_NUOVO_APPUNTAMENTO = """
    QDialog#dialogNuovoAppuntamento {
        background-color: #F6F1E8;
    }
"""

STYLE_RADIO_OPERATORE = """
    QRadioButton {
        color: #3F382E;
        background: transparent;
        spacing: 8px;
    }
    QRadioButton::indicator {
        width: 18px;
        height: 18px;
        border-radius: 9px;
        border: 2px solid #8A7F6D;
        background: #FFFFFF;
    }
    QRadioButton::indicator:hover {
        border: 2px solid #B08D3E;
    }
    QRadioButton::indicator:checked {
        border: 2px solid #8F6F2C;
        background: qradialgradient(
            cx: 0.5, cy: 0.5, radius: 0.45, fx: 0.5, fy: 0.5,
            stop: 0 #8F6F2C, stop: 0.55 #8F6F2C, stop: 0.68 #FFFFFF, stop: 1 #FFFFFF
        );
    }
"""

STYLE_CARD_NUOVO_APPUNTAMENTO = """
    QFrame#nuovoAppuntamentoCard {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 12px;
    }
    QLabel {
        color: #3F382E;
        background: transparent;
        border: none;
    }
    QLineEdit {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 8px 12px;
        color: #2E2923;
    }
    QLineEdit:focus {
        border: 2px solid #B08D3E;
        background-color: #FFFDF8;
    }
    QTextEdit {
        background-color: #F7F2E8;
        border: none;
        border-radius: 10px;
        padding: 10px;
        color: #3F382E;
    }
""" + STYLE_RADIO_OPERATORE

# Barra di caricamento: stessa card di Studio Planamente (crema, oro, percentuale).
BARRA_CARICAMENTO_STYLE = """
    QFrame#cardCaricamento {
        background-color: #FFFFFF;
        border: 1px solid #E4DCCB;
        border-radius: 16px;
    }
    QLabel#lblTitoloCaricamento {
        color: #26221C;
        font-size: 14pt;
        font-weight: bold;
        background: transparent;
    }
    QLabel#lblTestoCaricamento {
        color: #8A7F6D;
        font-size: 10pt;
        background: transparent;
    }
    QLabel#lblPercentoCaricamento {
        color: #B08D3E;
        font-size: 10pt;
        font-weight: bold;
        background: transparent;
    }
    QProgressBar#progCaricamento {
        background-color: #F1E9DA;
        border: none;
        border-radius: 9px;
        min-height: 18px;
        max-height: 18px;
    }
    QProgressBar#progCaricamento::chunk {
        border-radius: 9px;
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 #C9A457, stop:1 #8F6F2C
        );
    }
"""

CALENDAR_POPUP_STYLE = CALENDAR_NUOVO_APPUNTAMENTO_STYLE
