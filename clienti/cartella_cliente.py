"""Cartella Cliente: il pannello dove, per un cliente selezionato, si vedono
tutte le note prese dagli appuntamenti, con annessi gli allegati digitali.
Permette di sfogliare le note, aprirne l'anteprima (PDF/DOCX/XLSX/immagini),
aggiungere/cancellare note del giorno e selezionare le card per eliminarle.
Non parla mai col database direttamente dalla GUI: passa da db.py."""

from datetime import datetime
from html import escape
import os
from core import db
from core import style
from interfaccia.widgets_utili import deseleziona_tabella, click_in_finestra_modale
from clienti.aggiungi_nota import AggiungiNotaDialog  # <--- Importazione del nuovo modulo


# Stile della COLONNA DI DESTRA (pannello dettaglio nota) come nel riferimento
STYLE_PANNELLO_DESTRO = """
    QFrame {
        background-color: #F5EBD8;
        border: 1px solid #E2D5BC;
        border-radius: 10px;
        padding: 6px;
    }
"""

STYLE_LABEL_DESTRO = "font-weight: bold; color: #2c3e50;"

STYLE_AREA_NOTA_DESTRO = """
    QTextEdit {
        background-color: #f8f9fa;
        border: none;
        border-radius: 4px;
        padding: 8px;
        color: #2f3640;
    }
"""

STYLE_BTN_NOTA_DESTRO = """
    QPushButton {
        background-color: #B08D3E;
        color: #FFFFFF;
        font-weight: bold;
        font-size: 24pt;
        border-radius: 25px;
        border: none;
    }
    QPushButton:hover {
        background-color: #C9A457;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:pressed {
        background-color: #8F6F2C;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:disabled {
        background-color: #E7DFCC;
        color: #FFFFFF;
        border: none;
    }
"""

STYLE_BTN_CANCELLA_NOTA_DESTRO = """
    QPushButton {
        background-color: #B4543C;
        color: #FFFFFF;
        font-weight: bold;
        font-size: 18pt;
        border-radius: 25px;
        border: none;
    }
    QPushButton:hover {
        background-color: #C96A52;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:pressed {
        background-color: #983A26;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:disabled {
        background-color: #E7DFCC;
        color: #FFFFFF;
        border: none;
    }
"""

STYLE_BTN_SELEZIONA = """
    QPushButton {
        background-color: #5F7A8A;
        color: #FFFFFF;
        font-weight: bold;
        font-size: 11pt;
        border-radius: 14px;
        border: none;
        padding: 0 14px;
    }
    QPushButton:hover {
        background-color: #6F8B9C;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:pressed {
        background-color: #4C6371;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:disabled {
        background-color: #D8D2C2;
        color: #FFFFFF;
        border: none;
    }
"""

STYLE_BTN_ELIMINA_SELEZIONATI = """
    QPushButton {
        background-color: #8F533D;
        color: #FFFFFF;
        font-weight: bold;
        font-size: 11pt;
        border-radius: 14px;
        border: none;
        padding: 0 14px;
    }
    QPushButton:hover {
        background-color: #A8664C;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:pressed {
        background-color: #713C2A;
        color: #FFFFFF;
        border: none;
    }
    QPushButton:disabled {
        background-color: #E2DBCC;
        color: #FFFFFF;
        border: none;
    }
"""

HTML_INTESTAZIONE_DESTRO = "📂 Cliente: <span style='color: {color};'>{nome}</span>"

HTML_NOTA_DESTRO = (
    "<div style='margin-bottom: 10px;'>"
    "📅 <b>{data}</b><br>"
    "<span style='margin-left: 15px; display: block;'>{testo}</span>"
    "</div>"
    "<hr style='border: 0; border-top: 1px solid {border_color}; margin: 6px 0;'>"
)

from PySide6.QtCore import QFileInfo, Qt, Signal, QDate, QObject, QEvent, QTimer, QUrl, QSize
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QMessageBox,
    QGraphicsDropShadowEffect,
)

def _icona_matita_nera():
    """Matita nera di lato: gomma, ghiera, corpo e punta di legno con la mina."""
    lato = 64
    pix = QPixmap(lato, lato)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(32, 32)
    painter.rotate(42)
    painter.translate(-32, -32)
    painter.setPen(Qt.NoPen)

    painter.setBrush(QColor("#3A3A3A"))
    painter.drawRoundedRect(26, 3, 12, 9, 3, 3)

    painter.setBrush(QColor("#6E6E6E"))
    painter.drawRect(25, 11, 14, 8)
    painter.setPen(QPen(QColor("#2A2A2A"), 1.2))
    painter.drawLine(25, 14, 39, 14)
    painter.drawLine(25, 17, 39, 17)
    painter.setPen(Qt.NoPen)

    painter.setBrush(QColor("#111111"))
    painter.drawRoundedRect(26, 19, 12, 24, 1, 1)
    painter.setBrush(QColor("#3C3C3C"))
    painter.drawRect(26, 19, 3, 24)

    legno = QPainterPath()
    legno.moveTo(24, 43)
    legno.lineTo(40, 43)
    legno.lineTo(32, 56)
    legno.closeSubpath()
    painter.setBrush(QColor("#D7B07A"))
    painter.drawPath(legno)
    painter.setPen(QPen(QColor("#8C6A3E"), 0.8))
    painter.drawLine(32, 44, 32, 54)
    painter.setPen(Qt.NoPen)

    mina = QPainterPath()
    mina.moveTo(29, 52)
    mina.lineTo(35, 52)
    mina.lineTo(32, 60)
    mina.closeSubpath()
    painter.setBrush(QColor("#1A1A1A"))
    painter.drawPath(mina)

    painter.end()
    return QIcon(pix)


# Raggruppamenti di estensioni: servono a scegliere che tipo di anteprima mostrare
# quando l'utente clicca un allegato.
_ESTENSIONI_ANTEPRIMA_IMMAGINE = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico", ".tiff"}
_ESTENSIONI_ANTEPRIMA_TESTO = {
    ".txt", ".md", ".csv", ".log", ".py", ".json", ".xml", ".ini", ".cfg",
    ".html", ".css", ".ps1", ".bat", ".php", ".js", ".sql", ".yml", ".yaml",
}
_ESTENSIONI_ANTEPRIMA_PDF = {".pdf"}
_ESTENSIONI_ANTEPRIMA_DOCX = {".docx"}
_ESTENSIONI_ANTEPRIMA_XLSX = {".xlsx", ".xlsm", ".xltx"}


def _dimensione_umana(bytes_):
    """Trasforma i byte grezzi in una stringa leggibile tipo '1.4 MB'."""
    from math import log2

    try:
        n = float(bytes_)
        if n < 1024:
            return f"{n:.0f} B"
        esponente = min(4, int(log2(n) / 10))
        unita = ["KB", "MB", "GB", "TB"][esponente]
        return f"{n / (1024 ** (esponente + 1)):.1f} {unita}"
    except Exception:
        return str(bytes_)


def _frazione_caratteri_controllo(testo):
    """Stima se un contenuto ha molti byte di controllo (quindi è un file binario)."""
    n = len(testo)
    if not n:
        return 0.0
    conteggio = sum(1 for ch in testo if ord(ch) < 32 and ch not in "\t\n\r")
    return conteggio / n


def _estrazione_testo_docx(percorso_file):
    """Estrae il testo leggibile da un .docx (paragrafi + celle delle tabelle)."""
    import docx  # tipo: ignore[import-not-found]

    documento = docx.Document(percorso_file)
    righe = [p.text for p in documento.paragraphs if p.text.strip()]
    for tabella in documento.tables:
        for riga in tabella.rows:
            celle = [c.text.strip() for c in riga.cells]
            testo_riga = " | ".join(c for c in celle if c)
            if testo_riga:
                righe.append(testo_riga)
    if not righe:
        return "(il documento non contiene testo estraibile)"
    return "\n".join(righe)


def _estrazione_testo_xlsx(percorso_file):
    """Estrae il testo dal primo foglio di un .xlsx, fermandosi a 500 righe
    per non bloccare la GUI su file enormi."""
    import openpyxl  # tipo: ignore[import-not-found]

    # read_only=True + data_only=True: non carica la formattazione e restituisce
    # i valori delle formule già calcolati, che è quello che ci serve vedere.
    cartella = openpyxl.load_workbook(percorso_file, read_only=True, data_only=True)
    foglio = cartella.worksheets[0]
    righe = []
    try:
        for i, riga in enumerate(foglio.iter_rows(values_only=True)):
            if i >= 500:
                righe.append("… (altre righe omesse)")
                break
            valori = ["" if v is None else str(v) for v in riga]
            if any(valori):
                righe.append(" | ".join(valori))
    finally:
        cartella.close()
    if not righe:
        return "(il documento Excel non contiene dati)"
    return "\n".join(righe)


def _estrazione_testo_pdf(percorso_file):
    """Estrae il testo delle prime 20 pagine di un PDF con pdfplumber."""
    import pdfplumber  # tipo: ignore[import-not-found]

    blocchi = []
    # con pdfplumber.open come context manager il file viene chiuso anche se
    # l'estrazione esplode: evita di lasciare il file aperto su Windows.
    with pdfplumber.open(percorso_file) as pdf:
        for i, pagina in enumerate(pdf.pages):
            if i >= 20:
                blocchi.append("… (altre pagine omesse)")
                break
            testo = pagina.extract_text() or ""
            if testo.strip():
                blocchi.append(testo)
    return "\n\n".join(blocchi)


class _AreaImmagineAdattata(QScrollArea):
    """QScrollArea che adatta sempre l'immagine al viewport: il disegno resta
    completamente visibile senza barre di scorrimento orizzontali o verticali,
    mantenendo le proporzioni."""

    def __init__(self, pixmap, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E4DCCB; border-radius: 10px;")
        self._lbl = QLabel()
        self._lbl.setAlignment(Qt.AlignCenter)
        self.setWidget(self._lbl)
        self._lbl.setStyleSheet("background-color: transparent; color: #8A7F6D;")
        self._aggiorna_pixmap()

    def _aggiorna_pixmap(self):
        """Ricalcola la dimensione dell'immagine in base a quanto è grande
        la viewport in questo momento."""
        if self._pixmap is not None and not self._pixmap.isNull():
            dimensione = self.viewport().size()
            if dimensione.isValid() and not dimensione.isEmpty() and dimensione.width():
                # KeepAspectRatio: l'immagine si adatta senza deformarsi.
                self._lbl.setPixmap(
                    self._pixmap.scaled(
                        dimensione, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                )
        else:
            self._lbl.setText("Impossibile caricare l'immagine.")

    def resizeEvent(self, evento):
        # Ogni resize (finestra, splitter, cambio tab) richiede di ricalcolare
        # la pixmap, altrimenti l'immagine resterebbe sfocata o tagliata.
        super().resizeEvent(evento)
        self._aggiorna_pixmap()

    def showEvent(self, evento):
        # showEvent è il momento giusto: qui la viewport ha le dimensioni reali.
        super().showEvent(evento)
        self._aggiorna_pixmap()

    def wheelEvent(self, evento):
        # ignore() = nessuno zoom con la rotella: l'immagine è già adattata.
        evento.ignore()


class _EtichettaInfoFile(QLabel):
    """Pannello informativo per i file di cui non si può mostrare il contenuto."""

    def __init__(self, percorso_file, nome_file, parent=None):
        super().__init__(parent)
        try:
            dimensione = _dimensione_umana(os.path.getsize(percorso_file))
        except Exception:
            dimensione = "?"
        estensione = os.path.splitext(nome_file)[1].lower() or "(nessuna)"
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setText(
            "<div style='color:#5b5344; padding:40px; text-align:center;'>"
            f"<div style='font-size:16pt; margin-bottom:12px;'>📄 {escape(nome_file)}</div>"
            "<div style='font-size:12pt; line-height:1.6;'>"
            f"Tipo file: <b>{escape(estensione)}</b><br>"
            f"Dimensione: <b>{dimensione}</b>"
            "<div style='font-size:11pt; margin-top:18px; color:#8a8070;'>"
            "Anteprima del contenuto non disponibile per questo tipo di file:<br>"
            "usa il pulsante qui sotto per aprirlo con l'applicazione di sistema."
            "</div>"
            "</div>"
        )


class FileNotaClickable(QTextBrowser):
    """QTextBrowser che, invece di aprire da solo i link file:///, emette un
    segnale col percorso del file così l'app può mostrarne l'anteprima."""

    file_cliccato = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        # Disattivo entrambe le aperture automatiche: i link file:/// devono
        # passare da _ancora_sotto_puntatore e diventare un segnale, così
        # l'anteprima la gestiamo noi.
        self.setOpenExternalLinks(False)
        self.setOpenLinks(False)

    def _ancora_sotto_puntatore(self, pos):
        """Restituisce l'ancora sotto il puntatore, provando sia le coordinate
        del widget sia quelle della viewport (le coordinate degli eventi
        inoltrati da QAbstractScrollArea possono differire di pochi pixel)."""
        if pos is None:
            return ""
        candidati = [pos]
        try:
            candidati.append(pos - self.viewport().pos())
        except Exception:
            pass
        for p in candidati:
            ancora = self.anchorAt(p)
            if ancora and ancora.startswith("file:///"):
                return ancora
        return ""

    def mousePressEvent(self, event):
        # Se il click è su un'allegata (ancora file:///) emetto il segnale e
        # blocco l'evento, altrimenti QTextBrowser lo aprirebbe da solo.
        if event.button() == Qt.LeftButton:
            ancora = self._ancora_sotto_puntatore(event.pos())
            if ancora:
                self.file_cliccato.emit(ancora)
                event.accept()
                return
        super().mousePressEvent(event)


class AnteprimaAllegatoDialog(QDialog):
    """Mostra il contenuto di un allegato: anteprima per immagini e file di
    testo, altrimenti offre l'apertura con l'applicazione di sistema."""

    def __init__(self, percorso_file, nome_file, parent=None):
        super().__init__(parent)
        self.percorso_file = percorso_file
        # Mostra solo il nome originale dell'allegato (senza prefisso
        # "Cliente_aaaa_mm_gg_"): la regex gestisce sia trattini che
        # underscore, come nel resto del sito.
        nome_file = db.nome_originale_allegato(nome_file) or nome_file
        self.nome_file = nome_file
        self.setWindowTitle(f"Anteprima allegato – {nome_file}")
        self.resize(880, 620)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        estensione = os.path.splitext(nome_file)[1].lower()

        if estensione in _ESTENSIONI_ANTEPRIMA_IMMAGINE:
            area = _AreaImmagineAdattata(QPixmap(percorso_file))
            layout.addWidget(area, 1)
        elif estensione in _ESTENSIONI_ANTEPRIMA_PDF:
            layout.addWidget(self._anteprima_pdf(), 1)
        elif estensione in _ESTENSIONI_ANTEPRIMA_DOCX:
            layout.addWidget(self._anteprima_docx(), 1)
        elif estensione in _ESTENSIONI_ANTEPRIMA_XLSX:
            layout.addWidget(self._anteprima_xlsx(), 1)
        elif estensione in _ESTENSIONI_ANTEPRIMA_TESTO:
            txt = QTextBrowser()
            txt.setOpenExternalLinks(True)
            try:
                with open(percorso_file, "r", encoding="utf-8", errors="replace") as f:
                    contenuto = f.read()
            except Exception as e:
                contenuto = f"(Impossibile leggere il file: {e})"
            txt.setPlainText(contenuto)
            layout.addWidget(txt, 1)
        else:
            lbl = _EtichettaInfoFile(percorso_file, nome_file)
            layout.addWidget(lbl, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_scarica = QPushButton("📥 Scarica / salva file")
        btn_scarica.setMinimumHeight(36)
        btn_scarica.clicked.connect(self._scarica)
        btn_layout.addWidget(btn_scarica)

        btn_esterno = QPushButton("Apri con app esterna")
        btn_esterno.setMinimumHeight(36)
        btn_esterno.clicked.connect(self._apri_esterno)
        btn_layout.addWidget(btn_esterno)

        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setMinimumHeight(36)
        btn_chiudi.clicked.connect(self.accept)

        # Applica lo stile del sito (crema/carbone/oro) come nelle altre finestre.
        from core import style as _style_module

        if hasattr(_style_module, "APP_STYLE"):
            self.setStyleSheet(_style_module.APP_STYLE)
        if hasattr(_style_module, "STYLE_BTN_SALVA"):
            btn_scarica.setStyleSheet(_style_module.STYLE_BTN_SALVA)
        if hasattr(_style_module, "STYLE_BTN_UPLOAD"):
            btn_esterno.setStyleSheet(_style_module.STYLE_BTN_UPLOAD)
        if hasattr(_style_module, "STYLE_BTN_ANNULLA"):
            btn_chiudi.setStyleSheet(_style_module.STYLE_BTN_ANNULLA)

        btn_layout.addWidget(btn_chiudi)

        layout.addLayout(btn_layout)

    def _anteprima_pdf(self):
        """Anteprima PDF: estrae il testo e lo mostra in un QTextBrowser,
        cosi come mostrato nello stile del sito (crema/carbone/oro)."""
        from PySide6.QtWidgets import QTextBrowser

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        try:
            contenuto = _estrazione_testo_pdf(self.percorso_file)
        except Exception as exc:  # noqa: BLE001
            contenuto = f"(Impossibile leggere il PDF: {exc})"
        browser.setPlainText(contenuto)
        return browser

    def _anteprima_docx(self):
        """Anteprima DOCX: estrae il testo e lo mostra in un QTextBrowser."""
        from PySide6.QtWidgets import QTextBrowser

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        try:
            contenuto = _estrazione_testo_docx(self.percorso_file)
        except Exception as exc:  # noqa: BLE001
            contenuto = f"(Impossibile leggere il documento: {exc})"
        browser.setPlainText(contenuto)
        return browser

    def _anteprima_xlsx(self):
        """Anteprima XLSX: estrae il testo dei fogli e lo mostra in un QTextBrowser."""
        from PySide6.QtWidgets import QTextBrowser

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        try:
            contenuto = _estrazione_testo_xlsx(self.percorso_file)
        except Exception as exc:  # noqa: BLE001
            contenuto = f"(Impossibile leggere il foglio di calcolo: {exc})"
        browser.setPlainText(contenuto)
        return browser

    def showEvent(self, event):
        """Alla visualizzazione porta il dialogo al primo piano e al centro."""
        super().showEvent(event)
        self.raise_()
        self.activateWindow()

    def _scarica(self):
        """Salva una copia dell'allegato nella posizione scelta dall'utente."""
        import shutil
        cartella_default = os.path.join(os.path.expanduser("~"), "Downloads")
        suggerito = os.path.join(cartella_default, self.nome_file)
        dest, _ = QFileDialog.getSaveFileName(
            self, "Scarica / salva il file", suggerito, "Tutti i file (*)"
        )
        if not dest:
            return
        try:
            shutil.copy2(self.percorso_file, dest)
        except Exception as e:
            QMessageBox.warning(self, "Errore", f"Impossibile salvare il file:\n{e}")
            return
        QMessageBox.information(self, "File salvato", f"File salvato in:\n{dest}")

    def _apri_esterno(self):
        """Apre l'allegato con il programma predefinito di Windows e chiude."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.percorso_file))
        self.accept()


class _ClickPaginaCartellaDeseleziona(QObject):
    """Nella pagina Cartella Cliente un click su uno spazio 'vuoto' (sfondo,
    pannello della nota, ecc.) deseleziona la tabella 'Nome e Cognome'.
    I click su pulsanti, campo di ricerca, sulla tabella stessa e sugli
    elementi 'riservati' (es. pannello note con allegati) NON toccano la
    selezione."""

    def __init__(self, pagina, tabella, riservati=()):
        super().__init__(pagina)
        self.pagina = pagina
        self.tabella = tabella
        self.riservati = tuple(riservati)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            # Riferimento forte: evita che il filtro venga rimosso dal GC
            pagina._click_pagina_deseleziona = self

    def eventFilter(self, obj, event):
        if (
            event.type() == QEvent.MouseButtonPress
            and event.button() == Qt.LeftButton
            and isinstance(obj, QWidget)
            and obj.isVisible()
        ):
            if not click_in_finestra_modale(obj):
                # Click dentro le aree riservate (card, pannello note):
                # non deselezionare, neanche durante la propagazione verso l'alto.
                punto = event.globalPosition().toPoint()
                if any(
                    isinstance(r, QWidget) and r.isVisible()
                    and r.rect().contains(r.mapFromGlobal(punto))
                    for r in self.riservati
                ):
                    return False
                w = obj
                while w is not None:
                    if w is self.tabella or w is self.tabella.viewport():
                        return False  # la tabella gestisce da sola la selezione
                    if isinstance(w, (QAbstractButton, QLineEdit)):
                        return False  # pulsanti e ricerca: non toccare la selezione
                    if w is self.pagina:
                        deseleziona_tabella(self.tabella)
                        break
                    w = w.parentWidget() if isinstance(w, QWidget) else None
        return False


class CartellaClienteWidget(QWidget):
    """Widget principale della pagina: a sinistra la tabella dei clienti, a
    destra la cronologia note del cliente selezionato con i pulsanti
    aggiungi/cancella/elimina."""

    # Segnale opzionale se vuoi notificare l'esterno
    dati_richiesti_aggiornamento = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # Lista degli appuntamenti già filtrati per cliente: è la nostra
        # "sorgente dati" locale, il widget non rilegge il db da solo.
        self.tutti_appuntamenti = []
        self._card_espanse = set()
        self.init_ui()

    def init_ui(self):
        """Costruisce tutta l'interfaccia: barra di ricerca, splitter con
        elenco clienti a sinistra e pannello nota a destra."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 4, 10, 10)
        main_layout.setSpacing(6)

        # --- TITOLO ---
        lbl_titolo = QLabel("📁 Cartelle Cliente")
        if hasattr(style, "FONT_TITLE"):
            lbl_titolo.setFont(style.FONT_TITLE)
        else:
            lbl_titolo.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        
        lbl_titolo.setStyleSheet(getattr(style, "STYLE_LABEL_TITOLO", "color: #2c3e50;"))
        lbl_titolo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        main_layout.addWidget(lbl_titolo)

        # --- BARRA DI RICERCA ---
        search_layout = QHBoxLayout()
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(6)

        lbl_cerca = QLabel("🔍 Cerca:")
        if hasattr(style, "FONT_INPUT"):
            lbl_cerca.setFont(style.FONT_INPUT)
        search_layout.addWidget(lbl_cerca)

        self.input_cerca = QLineEdit()
        self.input_cerca.setPlaceholderText("Cerca per nome e cognome...")
        
        if hasattr(style, "FONT_INPUT"):
            self.input_cerca.setFont(style.FONT_INPUT)

        self.input_cerca.setStyleSheet(getattr(style, "STYLE_LINE_EDIT", ""))
        self.input_cerca.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.input_cerca.textChanged.connect(self.filtra_clienti)
        search_layout.addWidget(self.input_cerca)
        
        main_layout.addLayout(search_layout)

        # --- SPLITTER ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(getattr(style, "STYLE_SPLITTER", ""))
        splitter.setHandleWidth(0)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        main_layout.addWidget(splitter)

        # --- LISTA CLIENTI ---
        container_lista = QWidget()
        layout_lista = QVBoxLayout(container_lista)
        layout_lista.setContentsMargins(0, 0, 4, 0)
        layout_lista.setSpacing(2)

        lbl_elenco = QLabel("Elenco Clienti")
        if hasattr(style, "FONT_INPUT"):
            lbl_elenco.setFont(style.FONT_INPUT)
        lbl_elenco.setStyleSheet(getattr(style, "STYLE_LABEL_ELENCO", "font-weight: bold; color: #495057;"))
        layout_lista.addWidget(lbl_elenco)

        self.table_pazienti = QTableWidget()
        self.table_pazienti.setColumnCount(1)
        self.table_pazienti.setHorizontalHeaderLabels(["Nome e Cognome"])
        self.table_pazienti.setStyleSheet(getattr(style, "STYLE_TABLE_PAZIENTI", ""))
        
        if hasattr(style, "FONT_INPUT"):
            self.table_pazienti.setFont(style.FONT_INPUT)
        
        header = self.table_pazienti.horizontalHeader()
        if hasattr(style, "FONT_TABELLA_AGENDA"):
            header.setFont(style.FONT_TABELLA_AGENDA)
        elif hasattr(style, "FONT_FORM"):
            header.setFont(style.FONT_FORM)
        elif hasattr(style, "FONT_INPUT"):
            header.setFont(style.FONT_INPUT)
            
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_pazienti.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_pazienti.setSelectionMode(QTableWidget.SingleSelection)
        self.table_pazienti.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_pazienti.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        style.colora_colonna_numeri(self.table_pazienti)
        self.table_pazienti.setShowGrid(False)
        self.table_pazienti.itemSelectionChanged.connect(self.mostra_nota_cliente)
        
        layout_lista.addWidget(self.table_pazienti)
        splitter.addWidget(container_lista)

        # --- DETTAGLIO NOTA / CRONOLOGIA ---
        container_dettaglio = QFrame()
        container_dettaglio.setStyleSheet(STYLE_PANNELLO_DESTRO)
        
        layout_dettaglio = QVBoxLayout(container_dettaglio)
        layout_dettaglio.setContentsMargins(4, 4, 4, 4)
        layout_dettaglio.setSpacing(4)

        self.lbl_cartella_intestazione = QLabel("📂 Seleziona un Cliente")
        if hasattr(style, "FONT_TITLE"):
            self.lbl_cartella_intestazione.setFont(style.FONT_TITLE)
        elif hasattr(style, "FONT_INPUT"):
            self.lbl_cartella_intestazione.setFont(style.FONT_INPUT)
        self.lbl_cartella_intestazione.setStyleSheet(STYLE_LABEL_DESTRO)
        layout_dettaglio.addWidget(self.lbl_cartella_intestazione)

        self.text_and_button_container = QWidget()
        tb_layout = QVBoxLayout(self.text_and_button_container)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(0)

        self.txt_visualizza_nota = FileNotaClickable()
        self.txt_visualizza_nota.setReadOnly(True)
        if hasattr(style, "FONT_INPUT"):
            self.txt_visualizza_nota.setFont(style.FONT_INPUT)
        self.txt_visualizza_nota.setStyleSheet(STYLE_AREA_NOTA_DESTRO)
        self.txt_visualizza_nota.file_cliccato.connect(self._apri_allegato)
        tb_layout.addWidget(self.txt_visualizza_nota)

        # Area card moderne: una card per giorno (data, nota e 1° documento;
        # gli altri con un pulsante "Visualizza altri")
        # Le due viste (browser di testo e card) sono alternative: quando ci
        # sono appuntamenti col documento si mostra cards_area, altrimenti il
        # browser di testo classico.
        self.cards_area = QScrollArea()
        self.cards_area.setWidgetResizable(True)
        self.cards_area.setFrameShape(QFrame.NoFrame)
        self.cards_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.cards_contenitore = QWidget()
        self.cards_lay = QVBoxLayout(self.cards_contenitore)
        self.cards_lay.setContentsMargins(6, 6, 6, 6)
        self.cards_lay.setSpacing(14)
        self.cards_area.setWidget(self.cards_contenitore)
        self.cards_area.hide()
        tb_layout.addWidget(self.cards_area)

        layout_dettaglio.addWidget(self.text_and_button_container, 1)

        # --- STATO SELEZIONE MULTIPLA CARD ---
        self.modalita_selezione = False
        self.carte_selezionate = set()
        self._carte_attive = []

        # --- PULSANTI AGGIUNGI NOTA (+), CANCELLA NOTA, SELEZIONA CARD IN BASSO A DESTRA ---
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 4, 0, 0)
        btn_layout.setSpacing(6)

        self.btn_seleziona = QPushButton("Seleziona")
        self.btn_seleziona.setFixedHeight(60)
        self.btn_seleziona.setMinimumWidth(110)
        self.btn_seleziona.setStyleSheet(getattr(style, "STYLE_BTN_UPLOAD", STYLE_BTN_SELEZIONA))
        self.btn_seleziona.setToolTip("Seleziona una o più card da eliminare")
        self.btn_seleziona.setCursor(Qt.PointingHandCursor)
        self.btn_seleziona.clicked.connect(self.alterna_modalita_selezione)
        self.btn_seleziona.setEnabled(False)  # Attivo solo con almeno una card
        btn_layout.addWidget(self.btn_seleziona)

        btn_layout.addStretch()  # Spinge i pulsanti tutti a destra

        self.btn_elimina_selezionati = QPushButton("🗑 Elimina")
        self.btn_elimina_selezionati.setFixedHeight(60)
        self.btn_elimina_selezionati.setMinimumWidth(110)
        self.btn_elimina_selezionati.setStyleSheet(getattr(style, "BTN_ELIMINA_STYLE", STYLE_BTN_ELIMINA_SELEZIONATI))
        self.btn_elimina_selezionati.setToolTip("Elimina le card selezionate")
        self.btn_elimina_selezionati.setCursor(Qt.PointingHandCursor)
        self.btn_elimina_selezionati.clicked.connect(self.elimina_carte_selezionate)
        self.btn_elimina_selezionati.setEnabled(False)
        self.btn_elimina_selezionati.setVisible(False)
        btn_layout.addWidget(self.btn_elimina_selezionati)

        self.btn_cancella_nota = QPushButton("🗑")
        self.btn_cancella_nota.setFixedSize(60, 60)
        self.btn_cancella_nota.setStyleSheet(STYLE_BTN_CANCELLA_NOTA_DESTRO)
        self.btn_cancella_nota.setToolTip("Cancella la nota di oggi")
        self.btn_cancella_nota.clicked.connect(self.cancella_nota_oggi)
        self.btn_cancella_nota.setEnabled(False)  # Disabilitato di default
        btn_layout.addWidget(self.btn_cancella_nota)

        self.btn_aggiungi_nota = QPushButton("+")
        self.btn_aggiungi_nota.setFixedSize(60, 60)  
        
        self.btn_aggiungi_nota.setStyleSheet(STYLE_BTN_NOTA_DESTRO)
        
        self.btn_aggiungi_nota.setToolTip("Aggiungi una nota")
        self.btn_aggiungi_nota.clicked.connect(self.aggiungi_nota_oggi)
        self.btn_aggiungi_nota.setEnabled(False)  # Disabilitato di default

        btn_layout.addWidget(self.btn_aggiungi_nota)
        layout_dettaglio.addLayout(btn_layout)
        
        splitter.addWidget(container_dettaglio)
        
        # Dimensioni iniziali dello splitter
        splitter.setSizes([350, 650])

        # Click su uno spazio vuoto della pagina -> deseleziona "Nome e Cognome"
        # (il pannello note è escluso: i click sugli allegati non devono
        #  deselezionare il cliente)
        _ClickPaginaCartellaDeseleziona(
            self, self.table_pazienti,
            riservati=(self.txt_visualizza_nota, self.cards_contenitore, self.cards_area),
        )

    def imposta_dati(self, appuntamenti):
        """Riceve dal chiamante la lista appuntamenti e ricarica la tabella."""
        self.tutti_appuntamenti = appuntamenti
        self.aggiorna_tabella_pazienti()

    def aggiorna_dati_automatico(self, nuevos_appuntamenti):
        """Aggiornamento silenzioso (es. dopo un salvataggio): ricarica i dati
        mantenendo il cliente che era selezionato."""
        cliente_selezionato_corrente = None
        sel = self.table_pazienti.selectedItems()
        if sel:
            # Il nome vero del cliente lo teniamo nascosto in UserRole, così
            # non dipendiamo dal testo della cella (che può cambiare).
            cliente_selezionato_corrente = sel[0].data(Qt.UserRole)

        self.tutti_appuntamenti = nuevos_appuntamenti
        self.table_pazienti.blockSignals(True)
        try:
            self.aggiorna_tabella_pazienti()
            if cliente_selezionato_corrente:
                for row in range(self.table_pazienti.rowCount()):
                    item = self.table_pazienti.item(row, 0)
                    if item and item.data(Qt.UserRole) == cliente_selezionato_corrente:
                        self.table_pazienti.selectRow(row)
                        break
        finally:
            self.table_pazienti.blockSignals(False)

        if cliente_selezionato_corrente:
            trovato = False
            for row in range(self.table_pazienti.rowCount()):
                item = self.table_pazienti.item(row, 0)
                if item and item.data(Qt.UserRole) == cliente_selezionato_corrente:
                    trovato = True
                    break
            
            if trovato:
                self.mostra_nota_cliente()
            else:
                if self.modalita_selezione:
                    self.esci_da_selezione()
                self.cards_area.hide()
                self.txt_visualizza_nota.show()
                self.txt_visualizza_nota.clear()
                self.lbl_cartella_intestazione.setText("📂 Seleziona un cliente")
                self.btn_aggiungi_nota.setEnabled(False)
                self.btn_seleziona.setEnabled(False)

    def aggiorna_tabella_pazienti(self):
        """Ricostruisce la tabella dei clienti dagli appuntamenti ricevuti,
        applicando anche il filtro della barra di ricerca."""
        testo_filtro = self.input_cerca.text().lower().strip()
        
        # Due appuntamenti della stessa persona (stesso nome/cognome anche in
        # ordine diverso o maiuscole diverse E stesso telefono) contano come UNA.
        gruppi = {}
        for app in self.tutti_appuntamenti:
            nome = app.get("cliente", "").strip()
            if not nome:
                continue
            telefono = app.get("telefono", "") or ""
            chiave = db.chiave_univoca_persona(nome, telefono)
            voce = gruppi.setdefault(chiave, {"nomi": set(), "telefono": telefono})
            voce["nomi"].add(nome)
            if telefono and not voce["telefono"]:
                voce["telefono"] = telefono

        clienti = [
            (db._nome_piu_curato(voce["nomi"]), set(voce["nomi"]), voce["telefono"])
            for voce in gruppi.values()
        ]

        filtrati = [voce for voce in clienti if testo_filtro in voce[0].lower()]
        filtrati.sort(key=lambda voce: voce[0])

        self.table_pazienti.setRowCount(len(filtrati))
        for i, (nome, varianti, telefono) in enumerate(filtrati):
            item = QTableWidgetItem(nome)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            item.setData(Qt.UserRole, nome)
            item.setData(Qt.UserRole + 1, sorted(varianti))
            item.setData(Qt.UserRole + 2, telefono)

            if hasattr(style, "FONT_INPUT"):
                item.setFont(style.FONT_INPUT)

            self.table_pazienti.setItem(i, 0, item)

    def filtra_clienti(self):
        """Callback della barra di ricerca: ogni tasto digitato rilancia il filtro."""
        self.aggiorna_tabella_pazienti()

    def verifica_appuntamento_oggi(self, nome_cliente):
        """Restituisce True se il cliente ha almeno un appuntamento nella data odierna."""
        data_oggi_str = QDate.currentDate().toString("yyyy-MM-dd")
        for app in self.tutti_appuntamenti:
            if app.get("cliente", "").strip().lower() == nome_cliente.lower():
                data_app = app.get("data_appuntamento", "")
                if data_app == data_oggi_str:
                    return True
        return False

    def date_appuntamenti_futuri(self, nome_cliente):
        """Date ISO (AAAA-MM-GG) degli appuntamenti del cliente da oggi in poi, ordinate."""
        oggi_iso = QDate.currentDate().toString("yyyy-MM-dd")
        date_set = set()
        for app in self.tutti_appuntamenti:
            if app.get("cliente", "").strip().lower() == nome_cliente.lower():
                data = str(app.get("data_appuntamento", ""))[:10]
                if data and data >= oggi_iso:
                    date_set.add(data)
        return sorted(date_set)

    def _data_nota_predefinita(self, nome_cliente):
        """Data predefinita per il dialog: oggi se c'è un appuntamento oggi,
        altrimenti la data del prossimo appuntamento a partire da oggi."""
        oggi_iso = QDate.currentDate().toString("yyyy-MM-dd")
        if self.verifica_appuntamento_oggi(nome_cliente):
            return oggi_iso
        future = self.date_appuntamenti_futuri(nome_cliente)
        return future[0] if future else None

    def mostra_nota_cliente(self):
        """Aggiorna la cartella quando la selezione è ferma.

        Il clic su un altro cliente svuota la riga e poi ne sceglie una nuova.
        Disegnare a metà farebbe comparire e sparire il pannello vuoto.
        """
        self._nota_da_disegnare = True
        if getattr(self, "_nota_programmata", False):
            return
        self._nota_programmata = True
        QTimer.singleShot(0, self._disegna_nota_programmata)

    def _disegna_nota_programmata(self):
        self._nota_programmata = False
        if not getattr(self, "_nota_da_disegnare", False):
            return
        self._nota_da_disegnare = False
        self._disegna_nota_cliente()

    def _disegna_nota_cliente(self):
        """Legge le note dal db, abilita i pulsanti e costruisce le card."""
        sel = self.table_pazienti.selectedItems()
        if not sel:
            if self.modalita_selezione:
                self.esci_da_selezione()
            self._firma_note = None
            self.btn_aggiungi_nota.setEnabled(False)
            self.btn_cancella_nota.setEnabled(False)
            self.btn_seleziona.setEnabled(False)
            self.lbl_cartella_intestazione.setText("📂 Seleziona un Cliente")
            self.cards_area.hide()
            self.txt_visualizza_nota.show()
            self.txt_visualizza_nota.setHtml(style.HTML_NESSUNA_NOTA)
            return
        nome = sel[0].data(Qt.UserRole)
        nomi_persona = self._nomi_della_persona(sel[0])

        # Le note salvate con + possono avere il timestamp di caricamento
        # (con_ora=True) così nella card mostriamo l'ora dell'ultimo upload.
        #Nota: in tutto il file incapsulo le chiamate a db in hasattr(...) per
        # non far esplodere la pagina se una funzione non esiste più.
        note_db = self._note_di_tutti_i_nomi(nomi_persona)

        # Verifica se il cliente ha un appuntamento oggi o futuro
        # per abilitare/disabilitare il pulsante +. Anche una nota di OGGI in
        # corso (anche senza appuntamento del giorno) resta modificabile.
        date_future = self.date_appuntamenti_futuri(nome)
        oggi_btn = QDate.currentDate().toString("dd-MM-yyyy")
        nota_oggi_esistente = any(
            self._normalizza_data_nota(v[0]) == oggi_btn for v in note_db
        )
        puo_usare_piu = bool(date_future) or nota_oggi_esistente
        self.btn_aggiungi_nota.setEnabled(puo_usare_piu)

        if not puo_usare_piu:
            self.btn_aggiungi_nota.setToolTip("Impossibile aggiungere note: nessun appuntamento previsto da oggi in poi.")
        else:
            default_data = self._data_nota_predefinita(nome)
            lbl_default = QDate.currentDate().toString("dd-MM-yyyy") if default_data == QDate.currentDate().toString("yyyy-MM-dd") else default_data
            self.btn_aggiungi_nota.setToolTip(f"Aggiungi nota (oggi o prossimi appuntamenti, default: {lbl_default})")

        # Usa lo stile importato per l'intestazione
        intestazione_html = HTML_INTESTAZIONE_DESTRO.format(
            color="#000000", nome=nome
        )
        self.lbl_cartella_intestazione.setText(intestazione_html)

        # Il cestino elimina la nota della data di riferimento:
        # oggi se c'è un appuntamento oggi, altrimenti il prossimo appuntamento.
        data_canc = self._data_nota_predefinita(nome) or QDate.currentDate().toString("yyyy-MM-dd")
        data_canc_norm = self._normalizza_data_nota(data_canc)
        ha_nota_da_cancellare = any(
            self._normalizza_data_nota(voce[0]) == data_canc_norm
            for voce in note_db
        )
        self.btn_cancella_nota.setEnabled(ha_nota_da_cancellare)
        if ha_nota_da_cancellare:
            self.btn_cancella_nota.setToolTip(f"Cancella la nota del {data_canc_norm}")
        else:
            self.btn_cancella_nota.setToolTip(f"Nessuna nota salvata per il {data_canc_norm}")

        cronologia_appuntamenti = []
        for app in self.tutti_appuntamenti:
            if self._e_stessa_persona(app.get("cliente", ""), nomi_persona):
                nota_testo = app.get("note", "").strip()
                if nota_testo:
                    # Tuple (data, testo, allegati, ora): None negli allegati
                    # perché qui il documento non c'è, sta solo nelle note del db.
                    cronologia_appuntamenti.append(
                        (
                            app.get("data_appuntamento", "Data non specificata"),
                            nota_testo,
                            None,
                            None,
                        )
                    )

        note_unificate = self._unifica_note(note_db, cronologia_appuntamenti, con_ora=True)
        stati_giorni = tuple(
            (self._iso_dalla_data_norm(v[0]), self._stato_giorno(nome, self._iso_dalla_data_norm(v[0])))
            for v in note_unificate
        )
        firma = (nome, tuple((str(v[0]), str(v[1])) for v in note_unificate), stati_giorni)
        # Il rinnovo automatico non deve ricostruire le card se le note non
        # sono cambiate: altrimenti "Leggi tutto" si richiude da solo.
        if firma == getattr(self, "_firma_note", None):
            if note_unificate and self.cards_area.isVisible():
                return
            if not note_unificate and not self.cards_area.isVisible():
                return

        if self.modalita_selezione:
            self.esci_da_selezione()
        self._firma_note = firma

        # Raccoglie le icone dei tipi di file da mostrare accanto ai nomi
        self._icone_allegati = {}

        if not note_unificate:
            self.btn_seleziona.setEnabled(False)
            self.cards_area.hide()
            self.txt_visualizza_nota.show()
            self.txt_visualizza_nota.setHtml(style.HTML_NESSUNA_NOTA)
            return

        # In corso finché non c'è un prezzo, dal momento dell'appuntamento.
        # Pagato (prezzo maggiore di zero) diventa passato. Prima dell'orario è futuro.
        ordine_stato = {"in_corso": 0, "futuro": 1, "passato": 2}
        schede = []
        for voce in note_unificate:
            data_iso = self._iso_dalla_data_norm(voce[0])
            schede.append((ordine_stato.get(self._stato_giorno(nome, data_iso), 2), voce))
        schede.sort(key=lambda voce: voce[0])

        self._svuota_cards()
        self.txt_visualizza_nota.hide()
        for _, (data_str, testo, allegati, orario) in schede:
            stato = self._stato_giorno(nome, self._iso_dalla_data_norm(data_str))
            carta = self._card_giorno(data_str, testo, allegati, orario, stato=stato)
            self.cards_lay.addWidget(carta)
            carta.show()
        self.cards_lay.addStretch(1)
        self.cards_area.show()
        self.btn_seleziona.setEnabled(True)

    def _svuota_cards(self):
        """Svuota le card esistenti dal layout."""
        self._carte_attive = []
        self.carte_selezionate.clear()
        while self.cards_lay.count():
            voce = self.cards_lay.takeAt(0)
            widget = voce.widget()
            if widget is not None:
                widget.deleteLater()

    def _aggiungi_intestazione_card(self, testo, evidenzia=False):
        intestazione = QLabel(self.cards_contenitore)
        intestazione.setTextFormat(Qt.RichText)
        html = escape(testo)
        intestazione.setText(html)
        dimensione = "15pt" if evidenzia else "11pt"
        intestazione.setFont(QFont("Arial", 15 if evidenzia else 11))
        intestazione.setStyleSheet(
            "color: #2c3e50; background: transparent; border: none;"
            "font-weight: bold; font-size: {dimensione}; padding-top: 6px;".format(
                dimensione=dimensione,
            )
        )
        intestazione.setWordWrap(True)
        self.cards_lay.addWidget(intestazione)

    def _parole_nome(self, testo):
        return frozenset(parte.lower() for parte in str(testo or "").split() if parte)

    def _nomi_della_persona(self, item):
        nomi = []
        for valore in (item.data(Qt.UserRole), *(item.data(Qt.UserRole + 1) or [])):
            testo = str(valore or "").strip()
            if testo and testo not in nomi:
                nomi.append(testo)
        return nomi

    def _e_stessa_persona(self, nome_app, nomi):
        parole_app = self._parole_nome(nome_app)
        if not parole_app:
            return False
        return any(parole_app == self._parole_nome(nome) for nome in nomi)

    def _note_di_tutti_i_nomi(self, nomi):
        if not hasattr(db, "get_nota_paziente"):
            return []
        note = []
        viste = set()
        for nome in nomi:
            for voce in db.get_nota_paziente(nome, con_ora=True):
                chiave = (str(voce[0]), str(voce[1]))
                if chiave in viste:
                    continue
                viste.add(chiave)
                note.append(voce)
        return note

    @staticmethod
    def _e_pagato(valore):
        """Un prezzo presente e maggiore di zero significa pagato. Vuoto o 0,00 no."""
        testo = str(valore or "").replace("€", "").replace(" ", "").replace(",", ".").strip()
        if not testo:
            return False
        try:
            return float(testo) > 0
        except ValueError:
            return True

    def _stato_giorno(self, nome, data_iso):
        """In corso dall'orario dell'appuntamento finché non paga. Pagato = passato."""
        data_iso = str(data_iso or "")[:10]
        adesso = datetime.now().replace(second=0, microsecond=0)
        trovati = []
        for app in self.tutti_appuntamenti:
            if not self._e_stessa_persona(app.get("cliente", ""), [nome]):
                continue
            if str(app.get("data_appuntamento", ""))[:10] != data_iso:
                continue
            trovati.append(app)
        if not trovati:
            oggi = adesso.strftime("%Y-%m-%d")
            if data_iso > oggi:
                return "futuro"
            if data_iso < oggi:
                return "passato"
            return "in_corso"

        stati = []
        for app in trovati:
            if self._e_pagato(app.get("prezzi")):
                stati.append("passato")
                continue
            ora = str(app.get("ora_appuntamento") or "00:00")[:5]
            try:
                momento = datetime.strptime(f"{data_iso} {ora}", "%Y-%m-%d %H:%M")
            except ValueError:
                momento = datetime.strptime(data_iso, "%Y-%m-%d")
            stati.append("in_corso" if momento <= adesso else "futuro")
        if "in_corso" in stati:
            return "in_corso"
        if "futuro" in stati:
            return "futuro"
        return "passato"

    def _card_giorno(self, data_str, testo, allegati, orario_str="", stato="passato"):
        """Card di un giorno. Di default mostra SOLO gli ultimi contenuti
        caricati (ultima nota e ultimo file). Il pulsante destro
        'Leggi tutto ▼' espande la card mostrando tutte le altre note e file."""
        righe_file = []

        # L'ultima nota scritta sta sopra. Le precedenti, anche di ore diverse,
        # restano chiuse finché non si preme Leggi tutto.
        righe_nota = [r for r in str(testo or "").splitlines() if r.strip()]
        righe_nota.reverse()
        ha_più_note = len(righe_nota) > 1
        nota_anteprima = righe_nota[0] if righe_nota else ""
        nota_completa = "\n".join(righe_nota)

        in_corso = stato == "in_corso"
        # Nasce nel pannello e resta nascosta finché il layout non la sistema.
        # Senza genitore Windows la mostra un attimo come finestra a sé.
        card = QFrame(self.cards_contenitore)
        card.hide()
        card.setStyleSheet(
            "QFrame {{ background-color: #FFFFFF;"
            " border: 1px solid {bordo}; border-radius: 12px; }}".format(
                bordo="#C9A457" if in_corso else "#E2D5BC"
            )
        )
        card._bordo = "#C9A457" if in_corso else "#E2D5BC"
        card._data_carta_iso = self._iso_dalla_data_norm(data_str)
        card.installEventFilter(self)
        self._carte_attive.append(card)
        ombra = QGraphicsDropShadowEffect(card)
        ombra.setBlurRadius(24)
        ombra.setOffset(0, 3)
        ombra.setColor(QColor(0, 0, 0, int(0.08 * 255)))
        card.setGraphicsEffect(ombra)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        # Intestazione: data a sinistra; a destra conteggio, ora di caricamento
        # e pulsante 'Leggi tutto ▼' (quando ci sono altri contenuti).
        intestazione = QHBoxLayout()
        intestazione.setSpacing(8)
        titolo = QLabel(card)
        titolo.setTextFormat(Qt.RichText)
        titolo.setFont(QFont("Arial", 13))
        titolo.setText(
            "<span style='color: {colore}; font-weight: bold; font-size: 13pt;'>{data}</span>".format(
                colore="#FFFFFF" if in_corso else "#8F6F2C",
                data=escape(data_str),
            )
        )
        titolo.setStyleSheet(
            "background-color: {sfondo}; border-radius: 8px;"
            " font-size: 13pt; font-weight: bold; padding: 4px 10px;".format(
                sfondo="#B08D3E" if in_corso else "#F5EBD8",
            )
        )
        intestazione.addWidget(titolo)
        etichette_stato = {
            "in_corso": "Appuntamento in corso",
            "futuro": "Appuntamento futuro",
            "passato": "Appuntamento passato",
        }
        lbl_stato = QLabel(etichette_stato.get(stato, "Appuntamento passato"), card)
        lbl_stato.setFont(QFont("Arial", 13))
        if in_corso:
            lbl_stato.setStyleSheet(
                "color: #FFFFFF; background: #B08D3E; border-radius: 8px;"
                " font-size: 13pt; font-weight: bold; padding: 4px 10px;"
            )
        elif stato == "futuro":
            lbl_stato.setStyleSheet(
                "color: #8F6F2C; background: #F5EBD8; border-radius: 8px;"
                " font-size: 13pt; font-weight: bold; padding: 4px 10px;"
            )
        else:
            lbl_stato.setStyleSheet(
                "color: #6E6558; background: #F3EFE6; border-radius: 8px;"
                " font-size: 13pt; font-weight: bold; padding: 4px 10px;"
            )
        intestazione.addWidget(lbl_stato)
        intestazione.addStretch(1)
        if righe_file:
            conteggio = QLabel(
                f"{len(righe_file)} {'documenti' if len(righe_file) != 1 else 'documento'}",
                card,
            )
            conteggio.setStyleSheet("color: #8A7F6D; background: transparent; border: none;")
            intestazione.addWidget(conteggio)
        orario_txt = " ".join(str(orario_str or "").split())
        parti_orario = orario_txt.split()
        quando = ""
        if len(parti_orario) >= 2 and ":" in parti_orario[1]:
            quando = "{data}  {ora}".format(data=parti_orario[0], ora=parti_orario[1][:5])
        if quando:
            modifica = QLabel(quando, card)
            modifica.setTextFormat(Qt.PlainText)
            modifica.setFont(QFont("Arial", 13))
            modifica.setToolTip("Data e ora dell'ultima modifica della nota")
            modifica.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            modifica.setStyleSheet(
                "color: #000000; background: #F7F3EA; border-radius: 8px;"
                " font-size: 13pt; font-weight: bold; padding: 4px 10px;"
            )
            intestazione.addWidget(modifica)

        if nota_anteprima:
            btn_matita = QPushButton(card)
            btn_matita.setIcon(_icona_matita_nera())
            btn_matita.setIconSize(QSize(28, 28))
            btn_matita.setProperty("modifica_nota", True)
            btn_matita.setToolTip("Modifica la nota")
            btn_matita.setFixedSize(36, 36)
            btn_matita.setCursor(Qt.PointingHandCursor)
            btn_matita.setStyleSheet(
                "QPushButton { background: transparent; border: none; }"
                "QPushButton:hover { background: #F5EBD8; border-radius: 8px; }"
            )
            btn_matita.clicked.connect(
                lambda _=False, iso=card._data_carta_iso, originale=str(testo or ""): (
                    self.modifica_nota_giorno(iso, originale)
                )
            )
            intestazione.addWidget(btn_matita)

        extra_file = righe_file[1:]
        ha_altro = bool(extra_file) or ha_più_note
        btn_leggi = None
        if ha_altro:
            btn_leggi = QPushButton("Leggi tutto  ▼", card)
            btn_leggi.setToolTip("Mostra tutte le note di questo giorno")
            btn_leggi.setStyleSheet(
                "QPushButton { color: #8F6F2C; border: 1px solid #C9A457;"
                " background: #FFFFFF; border-radius: 8px; padding: 5px 12px;"
                " font-weight: bold; }"
                "QPushButton:hover { background: #F5EBD8; }"
            )
            btn_leggi.setCursor(Qt.PointingHandCursor)
        lay.addLayout(intestazione)

        # Visibile solo l'ultima nota. Le precedenti si aprono con Leggi tutto.
        stile_nota = (
            "color: #4a4235; background: #fffdf7; border: 1px solid #e2d5bc;"
            " border-radius: 8px; padding: 8px; font-size: 13pt;"
        )
        if nota_anteprima:
            lbl_testo = QLabel(card)
            lbl_testo.setFont(QFont("Arial", 13))
            lbl_testo.setTextFormat(Qt.RichText)
            lbl_testo.setWordWrap(True)
            lbl_testo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
            lbl_testo.setText(self._testo_puntinato(nota_anteprima))
            lbl_testo.setStyleSheet(stile_nota)
            lay.addWidget(lbl_testo)
        else:
            lbl_testo = None

        etichette_extra = []
        if ha_più_note:
            for riga in righe_nota[1:]:
                extra = QLabel(card)
                extra.setFont(QFont("Arial", 13))
                extra.setTextFormat(Qt.RichText)
                extra.setWordWrap(True)
                extra.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
                extra.setText(self._testo_puntinato(riga))
                extra.setStyleSheet(stile_nota)
                extra.setVisible(card._data_carta_iso in self._card_espanse)
                lay.addWidget(extra)
                etichette_extra.append(extra)

        if righe_file:
            lay.addWidget(righe_file[0])

        if ha_altro:
            # Pulsante 'Leggi tutto' in BASSO a destra della card. La riga del
            # pulsante è SEMPRE l'ultima della card: i file extra vengono
            # inseriti PRIMA di essa, così il pulsante non si sposta.
            piede = QHBoxLayout()
            piede.addStretch(1)
            piede.addWidget(btn_leggi)
            lay.addLayout(piede)

            # Closure con parametri di default "furbetti": servono a congelare
            # i valori del momento (espansa, docs, lbl...) e a poter cambiare
            # solo lo stato espansa[0] tra un click e l'altro.
            def _mostra(aperto, docs=extra_file, righe_extra=tuple(etichette_extra)):
                for extra in righe_extra:
                    extra.setVisible(aperto)
                for riga in docs:
                    riga.setVisible(aperto)
                btn_leggi.setText("Riduci  ▲" if aperto else "Leggi tutto  ▼")

            def _alterna(iso=card._data_carta_iso):
                aperto = iso not in self._card_espanse
                if aperto:
                    self._card_espanse.add(iso)
                else:
                    self._card_espanse.discard(iso)
                _mostra(aperto)

            btn_leggi.clicked.connect(lambda _checked=False: _alterna())
            if card._data_carta_iso in self._card_espanse:
                _mostra(True)

        return card

    def eventFilter(self, oggetto, evento):
        """Cattura i click sulle card quando la modalità di selezione è attiva:
        ogni click (sulla card o su un suo figlio) alterna la selezione."""
        if (
            self.modalita_selezione
            and evento.type() == QEvent.MouseButtonPress
            and evento.button() == Qt.LeftButton
            and isinstance(oggetto, QWidget)
        ):
            w = oggetto
            while w is not None and w is not self.cards_contenitore:
                if isinstance(w, QWidget) and w.property("modifica_nota"):
                    return super().eventFilter(oggetto, evento)
                if getattr(w, "_data_carta_iso", None):
                    self.alterna_selezione_carta(w)
                    evento.accept()
                    return True
                w = w.parentWidget() if isinstance(w, QWidget) else None
        return super().eventFilter(oggetto, evento)

    def alterna_modalita_selezione(self):
        """Attiva / disattiva la modalità di selezione multipla delle card."""
        if self.modalita_selezione:
            self.esci_da_selezione()
        else:
            self.entra_in_selezione()

    def entra_in_selezione(self):
        """Entra in modalità selezione: le card diventano selezionabili."""
        self.modalita_selezione = True
        self.carte_selezionate.clear()
        # In selezione il pulsante diventa "Annulla" e spariscono + e cestino
        # nota: due azioni in conflitto sulla stessa area.
        self.btn_seleziona.setText("Annulla")
        self.btn_seleziona.setStyleSheet(getattr(style, "STYLE_BTN_ANNULLA", STYLE_BTN_NOTA_DESTRO))
        self.btn_seleziona.setToolTip("Esci dalla modalità di selezione")
        self.btn_elimina_selezionati.setVisible(True)
        self.btn_elimina_selezionati.setEnabled(False)
        self.btn_elimina_selezionati.setText("🗑 Elimina")
        self.btn_cancella_nota.setVisible(False)
        self.btn_aggiungi_nota.setVisible(False)
        self._imposta_stato_carte_in_selezione(True)

    def esci_da_selezione(self):
        """Esce dalla modalità di selezione e ripristina lo stato normale."""
        self.modalita_selezione = False
        self.carte_selezionate.clear()
        self.btn_seleziona.setText("Seleziona")
        self.btn_seleziona.setStyleSheet(getattr(style, "STYLE_BTN_UPLOAD", STYLE_BTN_SELEZIONA))
        self.btn_seleziona.setToolTip("Seleziona una o più card da eliminare")
        self.btn_elimina_selezionati.setVisible(False)
        self.btn_elimina_selezionati.setEnabled(False)
        self.btn_cancella_nota.setVisible(True)
        self.btn_aggiungi_nota.setVisible(True)
        self._imposta_stato_carte_in_selezione(False)

    def _imposta_stato_carte_in_selezione(self, attivo):
        """Applica alle card lo stato da modalità selezione: cursore a mano,
        pulsanti interni disabilitati e stile di selezione."""
        for card in self._carte_attive:
            card.setCursor(Qt.PointingHandCursor if attivo else Qt.ArrowCursor)
            for b in card.findChildren(QAbstractButton):
                b.setEnabled(not attivo)
            self._stile_carta(card, card in self.carte_selezionate)

    def alterna_selezione_carta(self, card):
        """Alterna la selezione di una singola card e aggiorna i pulsanti."""
        if card in self.carte_selezionate:
            self.carte_selezionate.discard(card)
            self._stile_carta(card, False)
        else:
            self.carte_selezionate.add(card)
            self._stile_carta(card, True)
        n = len(self.carte_selezionate)
        self.btn_elimina_selezionati.setEnabled(n > 0)
        self.btn_elimina_selezionati.setText(f"🗑 Elimina ({n})" if n else "🗑 Elimina")

    def _stile_carta(self, card, selezionata):
        """Stile visivo della card: evidenziata (selezionata) o normale."""
        if selezionata:
            card.setStyleSheet(
                "QFrame { background-color: #FCEFCB;"
                " border: 2px solid #B08D3E; border-radius: 12px; }"
            )
        else:
            card.setStyleSheet(
                "QFrame {{ background-color: #FFFFFF;"
                " border: 1px solid {bordo}; border-radius: 12px; }}".format(
                    bordo=card._bordo
                )
            )

    def _stessa_persona(self, nome_a, nome_b):
        def parole(nome):
            return tuple(sorted(w.lower() for w in str(nome or "").split() if w))
        return bool(parole(nome_a)) and parole(nome_a) == parole(nome_b)

    def _allinea_nota_in_memoria(self, nome, data_iso, testo):
        """La cartella aperta mostra subito la nota appena scritta, prima del ricaricamento."""
        data = str(data_iso or "")[:10]
        for app in self.tutti_appuntamenti:
            if not self._stessa_persona(app.get("cliente", ""), nome):
                continue
            if str(app.get("data_appuntamento", ""))[:10] == data:
                app["note"] = testo

    def _scrivi_nota_ovunque(self, nome, data_iso, testo):
        db.sincronizza_nota_giorno(nome, data_iso, testo)
        self._allinea_nota_in_memoria(nome, data_iso, testo or "")
        from interfaccia.widgets_utili import finestra_principale

        finestra = finestra_principale(self)
        if finestra is not None:
            finestra.nota_giorno_locale(nome, data_iso, testo or "", ridisegna=False)
        self._firma_note = None

    def elimina_carte_selezionate(self):
        """Elimina (con conferma) tutte le note/giorni delle card selezionate."""
        sel = self.table_pazienti.selectedItems()
        if not sel:
            self.esci_da_selezione()
            return
        if not self.carte_selezionate:
            return
        nome = sel[0].data(Qt.UserRole)
        date_iso = sorted(
            {
                c._data_carta_iso
                for c in self.carte_selezionate
                if getattr(c, "_data_carta_iso", None)
            }
        )
        if not date_iso:
            return
        plurale = "le card selezionate" if len(date_iso) > 1 else "la card selezionata"
        giorni_fmt = ", ".join(self._normalizza_data_nota(d) for d in date_iso)

        box = style.nuovo_messaggio(self)
        box.setWindowTitle("Conferma Eliminazione")
        box.setIcon(QMessageBox.Question)
        box.setText(
            f"Vuoi eliminare <b>{plurale}</b> per <b>{escape(nome)}</b>?<br>"
            f"Giorni: <b>{escape(giorni_fmt)}</b>"
        )
        btn_si = box.addButton("Sì", QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("No", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        style.applica_tema_dialog(box)
        box.exec()
        if box.clickedButton() is not btn_si:
            return

        for data_iso in date_iso:
            try:
                self._scrivi_nota_ovunque(nome, data_iso, "")
            except Exception as e:
                QMessageBox.warning(self, "Errore", f"Errore durante l'eliminazione:\n{e}")
                return

        # Dopo aver cancellato ricarico la vista e avviso l'esterno, che
        # aggiornerà a sua volta le altre pagine.
        self.esci_da_selezione()
        self.mostra_nota_cliente()
        self.dati_richiesti_aggiornamento.emit()

    def _html_icona_nome(self, percorso, nome):
        """Icona del tipo di file (come in Esplora file) + nome del file."""
        import hashlib
        # Nome-risorsa univoco percorso: il QTextBrowser non accetta immagini
        # "float", quindi l'icona va registrata come risorsa e richiamata via src.
        nome_risorsa = "icona_allegato_" + hashlib.md5(
            str(percorso or nome).encode("utf-8")
        ).hexdigest()[:10]
        try:
            icona = QFileIconProvider().icon(QFileInfo(percorso)).pixmap(18, 18)
            self._icone_allegati[nome_risorsa] = icona
        except Exception:
            pass
        nome_originale = self._nome_originale_allegato(nome)
        return (
            f"<img src='{nome_risorsa}' width='18' height='18' align='middle'/> "
            f"{escape(nome_originale)}"
        )

    @staticmethod
    def _nome_originale_allegato(nome_file):
        """Rimuove dal nome il prefisso 'Cliente_data_' aggiunto in copia_allegato,
        lasciando SOLO il nome originale del file caricato."""
        import re
        m = re.search(r"_\d{4}-\d{2}-\d{2}_(.+)$", nome_file)
        return m.group(1) if m else nome_file

    def _html_allegati(self, percorsi):
        """Carica direttamente i file allegati dentro la nota (più di uno):
        immagini mostrate inline (clic per ingrandire), file di testo con il
        contenuto incorporato, altri tipi apribili con l'app di sistema.
        Accanto al nome di ogni file compare sempre la sua icona del tipo
        (come in Esplora file)."""
        elenco = db.parsa_allegati(percorsi)
        if not elenco:
            return ""
        blocchi = []
        for rel in elenco:
            percorso = db.percorso_allegato_assoluto(rel)
            if not percorso:
                continue
            nome = os.path.basename(percorso)
            estensione = os.path.splitext(nome)[1].lower()
            url = QUrl.fromLocalFile(percorso).toString()
            icona_nome = self._html_icona_nome(percorso, nome)

            if estensione in _ESTENSIONI_ANTEPRIMA_IMMAGINE:
                blocchi.append(
                    (
                        "<div style='margin-left: 15px; margin-top: 6px;'>"
                        "<a href='{url}' style='text-decoration:none;'>"
                        "<img src='{url}' width='280' "
                        "style='border-radius: 6px; border: 1px solid #d8cbb0;' "
                        "title='{nome} (clic per ingrandire)'/>"
                        "</a>"
                        "<div style='margin-top: 3px; color:#5b5344;'>{icona_nome}</div>"
                        "</div>"
                    ).format(url=url, nome=escape(self._nome_originale_allegato(nome)), icona_nome=icona_nome)
                )
                continue

            if estensione in _ESTENSIONI_ANTEPRIMA_TESTO:
                contenuto = ""
                try:
                    with open(percorso, "r", encoding="utf-8", errors="replace") as f:
                        contenuto = f.read()
                except Exception:
                    contenuto = ""
                if len(contenuto) > 800:
                    contenuto = contenuto[:800] + "\n…"
                testo_html = escape(contenuto) if contenuto else "(file vuoto)"
                blocchi.append(
                    (
                        "<div style='margin-left: 15px; margin-top: 6px;'>"
                        "<div style='background-color:#fffdf7; border:1px solid #e2d5bc; "
                        "border-radius:6px; padding:8px; white-space:pre-wrap; color:#4a4235;'>"
                        "{testo}"
                        "</div>"
                        "<div style='margin-top:4px; color:#5b5344;'>"
                        "<a href='{url}' style='color:#8F6F2C; text-decoration:none;'>"
                        "{icona_nome} — clic per leggere tutto</a>"
                        "</div>"
                        "</div>"
                    ).format(testo=testo_html, url=url, icona_nome=icona_nome)
                )
                continue

            blocchi.append(
                "<div style='margin-left: 15px; margin-top: 5px;'>"
                f"<a href='{url}' style='color:#8F6F2C; text-decoration:none;'>{icona_nome} — apri</a>"
                "</div>"
            )
        return "\n".join(blocchi)

    def _apri_allegato(self, url):
        """Apre l'allegato cliccato:
        - immagini e file di testo: anteprima interna con pulsante di download;
        - altri file (PDF, Word, Excel...): apertura diretta con il programma
          di sistema per vedere subito il contenuto."""
        percorso = QUrl(url).toLocalFile() or url
        if not os.path.isfile(percorso):
            QMessageBox.warning(
                self, "File non trovato",
                "Il file allegato non esiste più sul disco.",
            )
            return
        nome = os.path.basename(percorso)
        estensione = os.path.splitext(nome)[1].lower()
        # Immagini e file di testo: anteprima interna. Tutto il resto (PDF,
        # Word, Excel...) si apre direttamente col programma di sistema.
        if estensione in _ESTENSIONI_ANTEPRIMA_IMMAGINE or estensione in _ESTENSIONI_ANTEPRIMA_TESTO:
            dialog = AnteprimaAllegatoDialog(percorso, nome, parent=self)
            dialog.exec()
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(percorso))

    def _testo_puntinato(self, testo):
        """Converte il testo della nota in elenco a puntini: una riga = un punto.
        Le righe che iniziano già con '•' (scritte nei campi nota) restano invariate."""
        righe = []
        for riga in str(testo).splitlines():
            if not riga.strip():
                continue
            riga_pulita = riga.strip()
            if riga_pulita == "•":
                continue
            # Eventuali doppi (o più) puntini '• • testo' vengono riportati a
            # UN solo pallino: una nota con doppio pallino resta leggibile.
            while riga_pulita.startswith("•"):
                riga_pulita = riga_pulita[1:].lstrip()
            if not riga_pulita:
                continue
            righe.append("• " + escape(riga_pulita))
        if not righe:
            return ""
        return (
            "<span style='margin-left: 15px; display: block; font-style: normal; font-size: 13pt;'>"
            + "<br>".join(righe)
            + "</span>"
        )

    def _canon_testo_nota(self, testo):
        """Forma 'pulita' di un testo di nota usata per riconoscere i duplicati:
        toglie spazi di testa/coda e righe vuote. Due copie della stessa nota
        (es. una in note_clienti e una sull'appuntamento) che differiscono solo
        per spazi vengono considerate identiche."""
        return "\n".join(
            [l.strip() for l in str(testo or "").splitlines() if l.strip()]
        )

    def _unifica_note(self, note_db, cronologia_appuntamenti, con_ora=False):
        """Unisce le note della tabella note_clienti e quelle degli appuntamenti,
        normalizzando le date, eliminando i duplicati e ordinando dalla più recente.
        Se lo stesso giorno ha più note, vengono unite in una sola voce con la
        NOTA PIÙ RECENTE PER PRIMA.
        Le voci di note_db possono essere tuple (data, testo) o (data, testo, allegati);
        con `con_ora` le voci possono avere un quarto elemento (data/ora di
        caricamento) e vengono restituite tuple (data, testo, allegati, orario).
        Sono ammesse anche voci con solo allegati (senza testo)."""
        per_data = {}
        tempo_per_data = {}
        allegati_per_data = {}
        ultimo_tempo = {}
        date_ordine = []
        viste = set()
        # Ciclo su entrambe le fonti di note: dal db (note_clienti) e dagli
        # appuntamenti. La stessa nota può arrivare da entrambe, ecco il set
        # "viste" che serve a non mostrarla due volte.
        for origine in (note_db, cronologia_appuntamenti):
            for voce in origine:
                if len(voce) >= 3:
                    data_raw, testo, allegato = voce[0], voce[1], voce[2]
                else:
                    data_raw, testo = voce[0], voce[1]
                    allegato = None
                tempo = voce[3] if len(voce) > 3 else None
                allegati = db.parsa_allegati(allegato)
                # Vale sia una nota testuale, sia allegati, sia entrambi
                if not testo and not allegati:
                    continue
                data_norm = self._normalizza_data_nota(data_raw)
                # L'ORARIO dell'ULTIMO caricamento del giorno (nota O file):
                # conta anche i caricamenti che hanno SOLO file (senza testo),
                # così nell'angolo della card compare l'ora e non la data.
                t_key = self._tempo_key(tempo, data_norm)
                if data_norm not in ultimo_tempo or t_key > ultimo_tempo[data_norm][0]:
                    ultimo_tempo[data_norm] = (t_key, tempo)
                chiave = (data_norm, self._canon_testo_nota(testo))
                if chiave in viste:
                    continue
                viste.add(chiave)
                if data_norm not in per_data:
                    per_data[data_norm] = []
                    tempo_per_data[data_norm] = []
                    date_ordine.append(data_norm)
                if testo:
                    per_data[data_norm].append(testo)
                    tempo_per_data[data_norm].append((t_key, testo, tempo))
                if allegati and data_norm not in allegati_per_data:
                    allegati_per_data[data_norm] = allegati
        unificate = []
        for data in date_ordine:
            # Nota PIÙ RECENTE per prima
            corpora = tempo_per_data[data]
            corpora.sort(key=lambda x: x[0], reverse=True)
            testi_ordinati = [t for _, t, _ in corpora]
            orario = self._orario_da_tempo(
                ultimo_tempo[data][1] if data in ultimo_tempo else None, data
            )
            voce = (data, "\n".join(testi_ordinati), allegati_per_data.get(data))
            if con_ora:
                voce = (*voce, orario)
            unificate.append(voce)
        unificate.sort(key=lambda x: self._chiave_data_nota(x[0]), reverse=True)
        return unificate

    def _tempo_key(self, tempo, data_norm):
        """Ritorna una chiave ordinabile della data/ora di caricamento.
        Senza ora la nota viene considerata come caricata a inizio giornata,
        così le note appena inserite (con ora reale) restano in cima."""
        iso = str(self._iso_dalla_data_norm(data_norm)).replace("-", "")
        try:
            if hasattr(tempo, "strftime"):
                return tempo.strftime("%Y%m%d%H%M%S")
        except Exception:
            pass
        # Nessun orario disponibile -> inizio giornata
        if tempo is None or str(tempo).strip() == "":
            return iso + "000000"
        s = str(tempo).strip()
        if " " in s:
            s = s.split()[-1]
        p = s.split(":")
        if len(p) >= 2 and p[0].isdigit() and p[1].isdigit():
            return iso + "%02d%02d00" % (int(p[0]), int(p[1]))
        return iso + "000000"

    def _orario_da_tempo(self, tempo, data_norm):
        """Formatta il tempo di caricamento come 'GG-MM-AAAA HH:MM'.
        Disponibile solo l'ora -> usa la data del giorno + ora."""
        if tempo is None or str(tempo or "").strip() == "":
            return data_norm
        try:
            if hasattr(tempo, "strftime"):
                return tempo.strftime("%d-%m-%Y %H:%M")
        except Exception:
            pass
        s = str(tempo).strip()
        data_modifica = data_norm
        if " " in s:
            prima, s = s.split()[0], s.split()[-1]
            data_modifica = self._normalizza_data_nota(prima) or data_norm
        p = s.split(":")
        if len(p) >= 2 and p[0].isdigit() and p[1].isdigit():
            return "%s %02d:%02d" % (data_modifica, int(p[0]), int(p[1]))
        return data_norm

    def _normalizza_data_nota(self, data_raw):
        """Converte una data qualsiasi nel formato GG-MM-AAAA."""
        s = str(data_raw).strip()
        if len(s) == 10 and s.count("-") == 2:
            try:
                p1, p2, p3 = s.split("-")
                if len(p1) == 4:
                    return f"{p3}-{p2}-{p1}"
                return s
            except Exception:
                return s
        return s

    def _iso_dalla_data_norm(self, data_norm):
        """Converte una data GG-MM-AAAA nel formato ISO AAAA-MM-GG."""
        s = str(data_norm).strip()
        if len(s) == 10 and s.count("-") == 2:
            try:
                p1, p2, p3 = s.split("-")
                if len(p3) == 4:
                    return f"{p3}-{p2}-{p1}"
                return s
            except Exception:
                return s
        return s

    def _chiave_data_nota(self, data_str):
        """Ritorna una chiave ordinabile (anno, mese, giorno) per una data GG-MM-AAAA."""
        try:
            g, m, a = data_str.split("-")
            return (int(a), int(m), int(g))
        except Exception:
            return (0, 0, 0)

    def _testo_salvato_dalla_vista(self, testo_visibile):
        """La card mostra l'ultima riga sopra. In archivio resta l'ordine di scrittura."""
        righe = [r for r in str(testo_visibile or "").splitlines() if r.strip()]
        righe.reverse()
        return "\n".join(righe)

    def _archivio_con_nota_nuova_in_coda(self, precedente, attuale):
        """La nota appena aggiunta va in coda all'archivio: in card finisce sopra."""
        def righe(testo):
            return [riga for riga in str(testo or "").splitlines() if riga.strip()]

        def confronto(riga):
            testo = riga.strip()
            while testo.startswith("•"):
                testo = testo[1:].strip()
            return testo.casefold()

        vecchie = righe(precedente)
        nuove = righe(attuale)
        if not vecchie or nuove == vecchie:
            return "\n".join(nuove)
        vecchie_key = [confronto(riga) for riga in vecchie]
        nuove_key = [confronto(riga) for riga in nuove]
        n = len(vecchie_key)
        if len(nuove_key) >= n and nuove_key[:n] == vecchie_key:
            return "\n".join(nuove)
        if len(nuove_key) >= n and nuove_key[-n:] == vecchie_key:
            return "\n".join(vecchie + nuove[:-n])
        return "\n".join(nuove)

    def modifica_nota_giorno(self, data_iso, testo_visibile):
        """Apre la nota di quel giorno per modificarla."""
        sel = self.table_pazienti.selectedItems()
        if not sel or not data_iso:
            return
        nome = sel[0].data(Qt.UserRole)
        testo_visibile = str(testo_visibile or "").strip()
        dialog = AggiungiNotaDialog(
            nome,
            parent=self,
            nota_iniziale=testo_visibile,
            date_opzioni=[data_iso],
            data_default=data_iso,
            note_per_data={data_iso: testo_visibile},
        )
        if dialog.exec() != QDialog.Accepted:
            return
        # L'ultima riga scritta è la più recente: in archivio resta in fondo
        # e nella card, che le rigira, finisce in alto.
        nuovo = str(dialog.testo_inserito or "").strip()
        try:
            self._scrivi_nota_ovunque(nome, data_iso, nuovo)
        except ValueError as e:
            QMessageBox.warning(self, "Azione non consentita", str(e))
            return
        self.mostra_nota_cliente()
        self.dati_richiesti_aggiornamento.emit()

    def aggiungi_nota_oggi(self):
        """Metodo chiamato quando si clicca sul pulsante + per inserire una nota."""
        sel = self.table_pazienti.selectedItems()
        if not sel:
            return
        nome = sel[0].data(Qt.UserRole)

        note_db = db.get_nota_paziente(nome) if hasattr(db, "get_nota_paziente") else []
        oggi_iso = QDate.currentDate().toString("yyyy-MM-dd")
        oggi_norm = QDate.currentDate().toString("dd-MM-yyyy")
        ha_nota_oggi = any(
            self._normalizza_data_nota(v[0]) == oggi_norm for v in note_db
        )

        # Date tra cui scegliere: oggi (se c'è un appuntamento O una nota in
        # corso da modificare) + appuntamenti futuri
        date_scelte = self.date_appuntamenti_futuri(nome)
        if ha_nota_oggi and oggi_iso not in date_scelte:
            date_scelte = sorted(set(date_scelte) | {oggi_iso})
        if not date_scelte:
            QMessageBox.warning(
                self, 
                "Azione non consentita", 
                "Il cliente selezionato non ha alcun appuntamento programmato da oggi in poi. Non è possibile aggiungere una nota."
            )
            self.btn_aggiungi_nota.setEnabled(False)
            return

        # Data predefinita: se esiste una nota di OGGI in corso si apre subito
        # in modifica della nota di oggi; altrimenti oggi se c'è un appuntamento
        # oggi, altrimenti il prossimo.
        data_default = oggi_iso if ha_nota_oggi else self._data_nota_predefinita(nome)

        # --- APRE IL DIALOG PERSONALIZZATO DA aggiungi_nota.py ---
        # Precarica la nota già presente nella data predefinita (se esiste):
        # si vedono subito le note precedenti dello stesso giorno.

        data_prev_norm = self._normalizza_data_nota(data_default)

        note_db_pre = []
        allegati_per_data = {}
        note_per_data = {}
        for voce in note_db:
            data_raw = voce[0]
            testo = voce[1]
            allegato = voce[2] if len(voce) >= 3 else None
            data_norm = self._normalizza_data_nota(data_raw)
            if data_norm == data_prev_norm:
                note_db_pre.append((data_prev_norm, testo))
            iso_norm = self._iso_dalla_data_norm(data_norm)
            if testo:
                note_per_data.setdefault(iso_norm, []).append(testo)
            if allegato:
                lista_allegati = db.parsa_allegati(allegato)
                if lista_allegati:
                    allegati_per_data.setdefault(iso_norm, lista_allegati)

        # Anche le note presenti direttamente sugli appuntamenti (senza +)
        # vanno mostrate/precaricate nel giorno giusto.
        for app in self.tutti_appuntamenti:
            if app.get("cliente", "").strip().lower() == nome.lower():
                data_app = str(app.get("data_appuntamento", ""))[:10]
                testo_app = app.get("note", "").strip()
                if data_app and testo_app:
                    note_per_data.setdefault(data_app, []).append(testo_app)
        # Deduplica per giorno: due copie della stessa nota (note_clienti e
        # appuntamento) che differiscono solo per spazi contano come UNA.
        note_per_data_finali = {}
        for k, v in note_per_data.items():
            visti = set()
            righe = []
            for t in v:
                t = (t or "").strip()
                if not t or t in visti:
                    continue
                visti.add(t)
                righe.append(t)
            note_per_data_finali[k] = "\n".join(righe)
        note_per_data = note_per_data_finali

        cronologia_pre = []
        for app in self.tutti_appuntamenti:
            if (
                app.get("cliente", "").strip().lower() == nome.lower()
                and str(app.get("data_appuntamento", ""))[:10] == data_default
            ):
                testo_app = app.get("note", "").strip()
                if testo_app:
                    cronologia_pre.append((data_prev_norm, testo_app))

        unite_pre = self._unifica_note(note_db_pre, cronologia_pre)
        nota_iniziale = "\n".join(testo for _, testo, _ in unite_pre)

        dialog = AggiungiNotaDialog(
            nome,
            parent=self,
            nota_iniziale=nota_iniziale,
            date_opzioni=date_scelte,
            data_default=data_default,
            allegati_per_data=allegati_per_data,
            note_per_data=note_per_data,
        )
        if dialog.exec() != QDialog.Accepted:
            return

        testo_nota = str(dialog.testo_inserito or "").strip()
        data_scelta = dialog.data_selezionata_iso or data_default or oggi_iso
        precedente = note_per_data.get(data_scelta) or ""
        if not precedente and data_scelta == (data_default or oggi_iso):
            precedente = nota_iniziale
        testo_nota = self._archivio_con_nota_nuova_in_coda(precedente, testo_nota)
        allegato = dialog.allegato_finale

        # Salva la nota tramite il modulo db (regola: solo con appuntamento nella data scelta)
        if hasattr(db, "sincronizza_nota_giorno"):
            try:
                self._scrivi_nota_ovunque(nome, data_scelta, testo_nota)
            except ValueError as e:
                QMessageBox.warning(self, "Azione non consentita", str(e))
                self.btn_aggiungi_nota.setEnabled(False)
                return
            
            # Ricarica la vista delle note per mostrare la modifica in tempo reale
            self.mostra_nota_cliente()
            
            # Emetti il segnale di aggiornamento verso l'esterno
            self.dati_richiesti_aggiornamento.emit()

    def cancella_nota_oggi(self):
        """Elimina la nota salvata con il + per il cliente nella data di
        riferimento (oggi, altrimenti la data del prossimo appuntamento)."""
        sel = self.table_pazienti.selectedItems()
        if not sel:
            return
        nome = sel[0].data(Qt.UserRole)
        data_da_eliminare = self._data_nota_predefinita(nome) or QDate.currentDate().toString("yyyy-MM-dd")
        data_label = self._normalizza_data_nota(data_da_eliminare)

        box = style.nuovo_messaggio(self)
        box.setWindowTitle("Conferma Eliminazione")
        box.setIcon(QMessageBox.Question)
        box.setText(f"Vuoi eliminare la nota del <b>{data_label}</b> per <b>{nome}</b>?")
        btn_si = box.addButton("Sì", QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("No", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        style.applica_tema_dialog(box)
        box.exec()
        if box.clickedButton() is not btn_si:
            return

        try:
            self._scrivi_nota_ovunque(nome, data_da_eliminare, "")
        except Exception as e:
            QMessageBox.warning(self, "Errore", f"Errore durante l'eliminazione della nota:\n{e}")
            return

        self.btn_cancella_nota.setEnabled(False)
        self.mostra_nota_cliente()
        self.dati_richiesti_aggiornamento.emit()