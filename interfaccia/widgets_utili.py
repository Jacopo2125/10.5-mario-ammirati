from PySide6.QtCore import QDate, QDateTime, QEvent, QItemSelectionModel, QObject, QPoint, QRect, QRectF, QTimer, Qt
from shiboken6 import isValid
from PySide6.QtGui import QPainterPath, QRegion, QTextCursor, QTextListFormat, QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QCalendarWidget,
    QComboBox,
    QDateEdit,
    QAbstractItemView,
    QFrame,
    QListView,
    QListWidget,
    QMenu,
    QSpinBox,
    QTextEdit,
    QToolButton,
    QWidget,
    QWidgetAction,
)


_STILE_SUGGERIMENTI = """
    QListView {
        background-color: #FFFFFF;
        border: 1px solid #D8CDB8;
        border-radius: 10px;
        padding: 4px;
        outline: none;
        color: #2E2923;
        font-family: Arial;
        font-size: 14pt;
    }
    QListView QScrollBar:vertical {
        width: 0px;
        background: transparent;
    }
    QListView QScrollBar:horizontal {
        height: 0px;
        background: transparent;
    }
    QListView::item {
        min-height: 28px;
        padding: 6px 12px;
        border-radius: 8px;
    }
    QListView::item:selected, QListView::item:hover {
        background-color: #F5EBD8;
        color: #2E2923;
    }
"""


class _BordoSuggerimenti(QObject):
    """Tiene la tendina dei nomi con gli angoli arrotondati, come i campi."""

    def __init__(self, vista):
        super().__init__(vista)
        from core import style
        self.vista = vista
        vista.setFrameShape(QFrame.Shape.NoFrame)
        vista.setFont(style.FONT_INPUT)
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setStyleSheet(_STILE_SUGGERIMENTI)
        vista.installEventFilter(self)
        self._aggiorna()

    def eventFilter(self, obj, event):
        if obj is self.vista and event.type() in (QEvent.Type.Show, QEvent.Type.Resize):
            self._aggiorna()
            QTimer.singleShot(0, self._aggiorna)
        return False

    def _aggiorna(self):
        self.vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area = QRectF(self.vista.rect())
        if area.width() < 4 or area.height() < 4:
            return
        percorso = QPainterPath()
        percorso.addRoundedRect(area, 10, 10)
        self.vista.setMask(QRegion(percorso.toFillPolygon().toPolygon()))


def arrotonda_suggerimenti(completer):
    """La tendina sotto il nome usa lo stesso bordo arrotondato dei campi."""
    vista = completer.popup() if completer is not None else None
    if vista is None or getattr(completer, "_bordo_suggerimenti", None) is not None:
        return
    completer._bordo_suggerimenti = _BordoSuggerimenti(vista)


class SettimanaWidget(QFrame):
    """Barra settimanale navigabile con i pulsanti freccia."""

    def __init__(self, parent_tabella=None):
        super().__init__()
        self.parent_tabella = parent_tabella

    def wheelEvent(self, event: QWheelEvent):
        # Blocca la navigazione con la rotellina: la settimana cambia solo
        # tramite le frecce visibili nella barra.
        event.accept()


class ComboOrario(QComboBox):
    """Tendina degli orari: si apre sotto il campo, arrotondata, senza barra.

    Le ore che non entrano si scorrono con la rotella o il trackpad.
    """

    _STILE_LISTA = """
        QListView {
            background-color: #FFFFFF;
            border: 1px solid #D8CDB8;
            border-radius: 10px;
            padding: 4px;
            outline: none;
            color: #2E2923;
            font-family: Arial;
            font-size: 14pt;
        }
        QListView::item {
            min-height: 28px;
            padding: 6px 12px;
            border-radius: 8px;
        }
        QListView::item:selected, QListView::item:hover {
            background-color: #F5EBD8;
            color: #2E2923;
        }
        QScrollBar:vertical, QListView QScrollBar:vertical {
            width: 0px;
            max-width: 0px;
            background: transparent;
        }
        QScrollBar:horizontal, QListView QScrollBar:horizontal {
            height: 0px;
            max-height: 0px;
            background: transparent;
        }
        QScrollBar::handle:vertical, QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {
            height: 0px;
            width: 0px;
            background: none;
            border: none;
            image: none;
        }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sistema = False
        self._filtro_popup = False
        self._tendina_sospesa = False
        vista = QListView(self)
        vista.setFrameShape(QFrame.Shape.NoFrame)
        vista.setStyleSheet(self._STILE_LISTA)
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        vista.setMinimumHeight(0)
        try:
            from core import style
            self._stile_lista = style.StileComeWindows()
            self._stile_lista.setParent(self)
            vista.setStyle(self._stile_lista)
        except Exception:
            self._stile_lista = None
        self.setView(vista)

    def _contenitore_tendina(self):
        """La finestra della lista, solo se Qt l'ha già creata. Non va creata qui."""
        vista = self.view()
        if vista is None:
            return None
        contenitore = vista.parentWidget()
        if contenitore is None or contenitore is self or not contenitore.isWindow():
            return None
        return contenitore

    def sospendi_tendina(self):
        """Mentre si ricaricano le ore la lista non deve aprirsi da sola."""
        self._tendina_sospesa = True
        self.hidePopup()
        contenitore = self._contenitore_tendina()
        if contenitore is not None:
            contenitore.hide()
            contenitore.setAttribute(Qt.WA_DontShowOnScreen, True)

    def riprendi_tendina(self):
        contenitore = self._contenitore_tendina()
        if contenitore is not None:
            contenitore.hide()
            contenitore.setAttribute(Qt.WA_DontShowOnScreen, False)
        self._tendina_sospesa = False

    def _nascondi_barra(self):
        vista = self.view()
        if vista is None:
            return
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.setStyleSheet(self._STILE_LISTA)
        for barra in (vista.verticalScrollBar(), vista.horizontalScrollBar()):
            if barra is None:
                continue
            barra.hide()
            barra.setFixedSize(0, 0)
        contenitore = vista.parentWidget()
        if contenitore is None or contenitore is self:
            return
        if self._stile_lista is not None:
            contenitore.setStyle(self._stile_lista)
        if not self._filtro_popup:
            popup = vista.window()
            if popup is not None and popup is not self.window():
                popup.installEventFilter(self)
                self._filtro_popup = True
        for figlio in contenitore.findChildren(QWidget):
            if figlio is vista or figlio is vista.viewport():
                continue
            nome = figlio.metaObject().className() if figlio.metaObject() is not None else ""
            if "Scroller" in nome or "ScrollBar" in nome:
                figlio.hide()
                figlio.setFixedSize(0, 0)
                figlio.setMaximumSize(0, 0)

    def _arrotonda(self):
        vista = self.view()
        if vista is None:
            return
        popup = vista.window()
        if popup is None or popup is self.window():
            return
        self._nascondi_barra()
        area = QRectF(popup.rect())
        if area.width() < 4 or area.height() < 4:
            return
        percorso = QPainterPath()
        percorso.addRoundedRect(area, 10, 10)
        popup.setMask(QRegion(percorso.toFillPolygon().toPolygon()))

    def eventFilter(self, obj, event):
        if self._tendina_sospesa and event.type() == QEvent.Type.Show:
            contenitore = self._contenitore_tendina()
            if obj is contenitore:
                contenitore.hide()
                return True
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.Move) and not self._sistema:
            vista = self.view()
            popup = vista.window() if vista is not None else None
            if obj is popup:
                self._sistema = True
                try:
                    self._tieni_dentro()
                    self._arrotonda()
                finally:
                    self._sistema = False
        return False

    def showPopup(self):
        if self._tendina_sospesa:
            return
        vista = self.view()
        if vista is not None:
            vista.setStyleSheet(self._STILE_LISTA)
            vista.setMaximumHeight(16777215)
        self._sistema = True
        try:
            super().showPopup()
            self._tieni_dentro()
            self._arrotonda()
        finally:
            self._sistema = False
        QTimer.singleShot(0, self._sistema_dopo)
        QTimer.singleShot(40, self._sistema_dopo)

    def _sistema_dopo(self):
        if self._sistema:
            return
        vista = self.view()
        popup = vista.window() if vista is not None else None
        if popup is None or popup is self.window() or not popup.isVisible():
            return
        self._sistema = True
        try:
            self._nascondi_barra()
            self._arrotonda()
        finally:
            self._sistema = False

    def _tieni_dentro(self):
        vista = self.view()
        if vista is None:
            return
        popup = vista.window()
        finestra = self.window()
        if popup is None or finestra is None or popup is finestra or not popup.isVisible():
            return
        angolo = finestra.mapToGlobal(QPoint(0, 0))
        area = QRect(angolo, finestra.size()).adjusted(6, 6, -6, -6)
        if area.width() < 40 or area.height() < 40:
            return
        geo = popup.geometry()
        # Sempre sotto il campo. L'altezza si ferma al bordo della finestra:
        # le ore che non entrano si scorrono con la rotella, senza barra.
        basso = self.mapToGlobal(QPoint(0, self.height()))
        spazio = area.bottom() - basso.y()
        altezza = min(geo.height(), max(1, spazio))
        y = basso.y()
        if y + altezza > area.bottom():
            altezza = max(1, area.bottom() - y)
        larghezza = min(max(geo.width(), self.width()), area.width())
        x = geo.x()
        if x < area.left():
            x = area.left()
        if x + larghezza > area.right():
            x = area.right() - larghezza
        destinazione = QRect(x, y, larghezza, altezza)
        if popup.geometry() == destinazione:
            self._arrotonda()
            return
        vista.setMinimumHeight(0)
        popup.setMinimumHeight(0)
        popup.setMaximumHeight(altezza)
        vista.setMaximumHeight(altezza)
        popup.setGeometry(destinazione)
        self._arrotonda()

class CalendarioPopup(QCalendarWidget):
    """Calendario a comparsa mostrato sotto il campo data."""

    def __init__(self, date_edit: QDateEdit, popup_style: str = None, font=None, data_minima: QDate = None):
        # Figlio del campo: se nasce senza genitore Windows lo mostra un attimo
        # come finestra vera, poi lo nasconde.
        super().__init__(date_edit)
        self.hide()
        self.date_edit = date_edit
        self._data_minima = data_minima if isinstance(data_minima, QDate) and data_minima.isValid() else None

        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.hide()

        if popup_style is None:
            try:
                from core import style
                popup_style = style.CALENDAR_POPUP_STYLE
            except Exception:
                popup_style = ""
        if popup_style:
            self.setStyleSheet(popup_style)
        if font is not None:
            self.setFont(font)

        self.setFirstDayOfWeek(Qt.Monday)
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.setGridVisible(False)
        oggi = QDate.currentDate()
        minimo = self._data_minima or oggi
        anno_massimo = max(oggi.year(), minimo.year()) + 10
        self.setDateRange(minimo, QDate(anno_massimo, 12, 31))
        self.setSelectedDate(date_edit.date())
        self.setMinimumSize(380, 200)
        self.resize(380, 320)
        self.clicked.connect(self._selezionato)
        integra_menu_anno(
            self,
            anno_limite=anno_massimo,
            anno_minimo=minimo.year(),
        )
        integra_menu_mesi(self)

    def _selezionato(self, date: QDate):
        """Giornata cliccata nel calendario: la scrive nel campo data e chiude il popup."""
        if not isValid(self.date_edit):
            self.close()
            return
        if self._data_minima is not None and date < self._data_minima:
            return
        self.date_edit.setDate(date)
        self._nascondi_calendario_nativo()
        self.close()

    def _nascondi_calendario_nativo(self):
        """Il campo data ha anche il calendario di Qt: non deve aprirsi insieme a questo."""
        edit = self.date_edit
        if edit is None or not isValid(edit):
            return
        try:
            nativo = edit.calendarWidget()
        except RuntimeError:
            return
        if nativo is None or nativo is self or not nativo.isVisible():
            return
        finestra = nativo.window()
        if finestra is not None and isValid(finestra) and finestra is not edit.window():
            finestra.hide()
        nativo.hide()

    def show_popup(self):
        """Mostra il calendario sotto il campo data (e non sopra), adattandolo allo spazio rimasto."""
        if not isValid(self.date_edit):
            return
        # Si apre SEMPRE sotto il campo data, mai sopra: se sotto non c'è
        # abbastanza spazio, il popup si riduce in altezza per entrarci.
        pos = self.date_edit.mapToGlobal(QPoint(0, self.date_edit.height() + 4))
        screen = self.date_edit.screen()
        screen_geo = screen.availableGeometry() if screen is not None else None
        x = pos.x()
        y = pos.y()
        if screen_geo is not None:
            if x + self.width() > screen_geo.right():
                x = max(screen_geo.left(), screen_geo.right() - self.width())
            spazio_sotto = screen_geo.bottom() - y
            if spazio_sotto < 0:
                y = screen_geo.bottom()
                spazio_sotto = 0
            if spazio_sotto >= 320:
                if self.height() != 320:
                    self.resize(self.width(), 320)
            elif self.height() > max(200, spazio_sotto):
                self.resize(self.width(), max(200, spazio_sotto))
        self._nascondi_calendario_nativo()
        self.setGeometry(x, y, self.width(), self.height())
        self.show()


class _ClickApriCalendario(QObject):
    """Event filter: apre il popup del calendario cliccando sul campo (come sull'icona)."""

    def __init__(self, date_edit: QDateEdit, popup_style: str = None, data_minima: QDate = None):
        super().__init__(date_edit)
        self.date_edit = date_edit
        self.popup = CalendarioPopup(
            date_edit, popup_style=popup_style, font=date_edit.font(), data_minima=data_minima,
        )
        # mantiene in vita il popup
        date_edit._calendario_popup = self.popup

        # Solo il campo e l'icona. Il calendario nativo e il nostro popup
        # restano fuori: un clic lì dentro non deve riaprirli e richiuderli.
        nativo = date_edit.calendarWidget()
        date_edit.installEventFilter(self)
        for target in date_edit.findChildren(QWidget):
            if self.popup is not None and (target is self.popup or self.popup.isAncestorOf(target)):
                continue
            if nativo is not None and (target is nativo or nativo.isAncestorOf(target)):
                continue
            target.installEventFilter(self)
        date_edit.destroyed.connect(self._rilascia)

    def _rilascia(self, *_argomenti):
        """Il campo data è stato chiuso: il filtro non deve più toccarlo."""
        self.date_edit = None
        popup = self.popup
        self.popup = None
        if popup is not None and isValid(popup):
            popup.close()
            popup.deleteLater()

    def _edit_valido(self):
        edit = self.date_edit
        return edit is not None and isValid(edit)

    def eventFilter(self, obj, event):
        """Il clic sul campo apre il calendario solo a tasto rilasciato.

        Se si apre mentre il tasto è ancora premuto, Qt chiude subito il popup
        e a schermo resta solo una finestra che compare e scompare.
        """
        try:
            if not self._edit_valido():
                return False
            tipo = event.type()
            clic = tipo in (
                QEvent.Type.MouseButtonPress,
                QEvent.Type.MouseButtonRelease,
                QEvent.Type.MouseButtonDblClick,
            )
            bloccato = bool(self.date_edit.property("solo_visualizzazione")) or not self.date_edit.isEnabled()
            if bloccato and tipo in (
                QEvent.Type.MouseButtonPress,
                QEvent.Type.MouseButtonRelease,
                QEvent.Type.MouseButtonDblClick,
                QEvent.Type.Wheel,
                QEvent.Type.KeyPress,
                QEvent.Type.KeyRelease,
            ):
                self._chiudi_popup()
                return True
            if clic and event.button() == Qt.LeftButton:
                if tipo == QEvent.Type.MouseButtonRelease:
                    QTimer.singleShot(0, self._alterna_popup)
                return True
            return super().eventFilter(obj, event)
        except RuntimeError:
            return False

    def _chiudi_popup(self):
        if self.popup is not None and isValid(self.popup) and self.popup.isVisible():
            self.popup.close()

    def _alterna_popup(self):
        if not self._edit_valido() or self.popup is None or not isValid(self.popup):
            return
        if self.date_edit.property("solo_visualizzazione") or not self.date_edit.isEnabled():
            self._chiudi_popup()
            return
        if self.popup.isVisible():
            self.popup.close()
            return
        self.popup.show_popup()


def abilita_click_apri_calendario(date_edit: QDateEdit, popup_style: str = None, data_minima: QDate = None):
    """Abilita l'apertura del calendario cliccando ovunque sul campo data."""
    if date_edit is not None:
        _ClickApriCalendario(date_edit, popup_style=popup_style, data_minima=data_minima)

def integra_menu_anno(calendar: QCalendarWidget, anno_limite=None, anno_minimo=None):
    """Aggiunge al calendario una tendina anni, come quella dei mesi.

    L'elenco va da 10 anni prima a 10 anni dopo l'anno attuale.
    """
    oggi_anno = QDate.currentDate().year()
    if anno_limite is None:
        anno_limite = oggi_anno + 10
    if anno_minimo is None:
        anno_minimo = oggi_anno - 10

    # Qt mette un QSpinBox (le frecce su/giù) dentro l'intestazione del calendario:
    # lo nascondiamo perché al suo posto mettiamo la tendina degli anni.
    spin_box = calendar.findChild(QSpinBox)
    if spin_box:
        spin_box.hide()

    # Il pulsante dell'anno è l'unico QToolButton con un numero di 4 cifre.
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

    # Il menu usa una QListWidget come widget: si comporta come un elenco cliccabile
    # e si può colorare con la stessa classe CSS "AnnoMenu" usata per i mesi.
    list_widget = QListWidget(menu_anno)
    list_widget.setFixedWidth(100)
    list_widget.setFixedHeight(220)
    list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    # Anni in ordine decrescente: dal più lontano nel futuro al più lontano nel passato.
    if anno_minimo > anno_limite:
        anno_minimo = anno_limite
    for anno in range(anno_limite, anno_minimo - 1, -1):
        list_widget.addItem(str(anno))

    data_sel = calendar.selectedDate()
    anno_sel = data_sel.year() if data_sel.isValid() else anno_limite
    items = list_widget.findItems(str(anno_sel), Qt.MatchExactly)
    if items:
        list_widget.setCurrentItem(items[0])
        list_widget.scrollToItem(items[0])

    action = QWidgetAction(menu_anno)
    action.setDefaultWidget(list_widget)
    menu_anno.addAction(action)

    def on_item_clicked(item):
        """Anno scelto dalla tendina: passa il calendario a quell'anno mantenendo mese e giorno."""
        anno = int(item.text())
        data = calendar.selectedDate()
        if not data.isValid():
            data = QDate.currentDate()
        mese = data.month()
        # Se il giorno non esiste in quel mese (es. 31 febbraio) si sceglie l'ultimo.
        giorno = min(data.day(), QDate(anno, mese, 1).daysInMonth())
        new_date = QDate(anno, mese, giorno)
        calendar.setSelectedDate(new_date)
        calendar.setCurrentPage(anno, mese)
        menu_anno.close()

    list_widget.itemClicked.connect(on_item_clicked)

    btn_anno.setMenu(menu_anno)
    btn_anno.setPopupMode(QToolButton.InstantPopup)


def integra_menu_mesi(calendar: QCalendarWidget):
    """Applica ai mesi la stessa tendina usata per gli anni (elenco mesi con lo stile AnnoMenu)."""
    mesi = [
        "Gennaio", "Febbraio", "Marzo", "Aprile",
        "Maggio", "Giugno", "Luglio", "Agosto",
        "Settembre", "Ottobre", "Novembre", "Dicembre",
    ]

    btn_mese = None
    # Il pulsante del mese è il primo QToolButton con un testo NON numerico.
    for btn in calendar.findChildren(QToolButton):
        txt = btn.text().strip()
        if txt and not txt.isdigit():
            btn_mese = btn
            break

    if not btn_mese:
        return

    menu_mese = QMenu(btn_mese)
    menu_mese.setProperty("class", "AnnoMenu")

    list_widget = QListWidget(menu_mese)
    list_widget.setFixedWidth(120)
    list_widget.setFixedHeight(190)
    list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    for m in mesi:
        list_widget.addItem(m)

    data_sel = calendar.selectedDate()
    mese_sel = data_sel.month() if data_sel.isValid() else QDate.currentDate().month()
    items = list_widget.findItems(mesi[mese_sel - 1], Qt.MatchExactly)
    if items:
        list_widget.setCurrentItem(items[0])
        list_widget.scrollToItem(items[0])

    action = QWidgetAction(menu_mese)
    action.setDefaultWidget(list_widget)
    menu_mese.addAction(action)

    def on_item_clicked(item):
        """Mese scelto dalla tendina: passa il calendario a quel mese mantenendo anno e giorno."""
        mese = mesi.index(item.text()) + 1
        data = calendar.selectedDate()
        if not data.isValid():
            data = QDate.currentDate()
        anno = data.year()
        # Guardia contro i mesi con meno giorni (es. 31 -> febbraio).
        giorno = min(data.day(), QDate(anno, mese, 1).daysInMonth())
        new_date = QDate(anno, mese, giorno)
        calendar.setSelectedDate(new_date)
        calendar.setCurrentPage(anno, mese)
        menu_mese.close()

    list_widget.itemClicked.connect(on_item_clicked)

    btn_mese.setMenu(menu_mese)
    btn_mese.setPopupMode(QToolButton.InstantPopup)

class _CampoNotaPuntinato(QObject):
    """Gestisce i campi nota come una vera lista puntata:
    - il puntino compare appena si inizia a scrivere;
    - premendo Invio si aggiunge un nuovo pallino;
    - Shift+Invio fa il semplice a-capo dentro la stessa voce (senza pallino);
    - quando una riga va a capo da sola (testo lungo), il seguito resta
      allineato dopo il pallino, come in un elenco puntato vero.
    """

    def __init__(self, edit: QTextEdit):
        super().__init__(edit)
        self.edit = edit
        # '_in_sync' evita il loop: mentre riscriviamo il testo a noi stessi
        # il segnale textChanged non deve richiamare le nostre manipolazioni.
        self._in_sync = False
        edit.installEventFilter(self)
        edit.textChanged.connect(self._sincronizza_elenco)
        # Converte subito l'eventuale testo già presente (es. nota caricata)
        self._conversione_iniziale()

    @staticmethod
    def _formato_lista() -> QTextListFormat:
        """Formato dell'elenco puntato (pallino tondo)."""
        lf = QTextListFormat()
        lf.setStyle(QTextListFormat.Style.ListDisc)
        return lf

    @staticmethod
    def _togli_pallino(testo: str) -> str:
        """Rimuove l'eventuale '• ' iniziale già scritto nel testo (anche se
        ripetuto: un doppio pallino torna a un solo testo pulito)."""
        pulito = testo.lstrip()
        while pulito.startswith("•"):
            pulito = pulito[1:].lstrip()
        return pulito

    @staticmethod
    def _togli_dalla_lista(cursor: QTextCursor):
        """Toglie il blocco corrente dalla lista (riga di proseguimento)."""
        blocco = cursor.block()
        lista = blocco.textList()
        if lista is not None:
            lista.remove(blocco)

    def _conversione_iniziale(self):
        """Trasforma un testo semplice (es. nota salvata come '• riga') in una
        lista vera: ogni riga puntata diventa un elemento; le righe vuote e
        quelle di proseguimento restano SENZA pallino."""
        if self._in_sync:
            return
        self._in_sync = True
        try:
            if self.edit.toPlainText() == "":
                return
            righe = self.edit.toPlainText().split("\n")
            cursor = QTextCursor(self.edit.document())
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.removeSelectedText()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            for i, riga in enumerate(righe):
                if i > 0:
                    cursor.insertBlock()
                pulita = self._togli_pallino(riga)
                puntata = riga.lstrip().startswith("•")
                if pulita:
                    cursor.insertText(pulita)
                if puntata:
                    cursor.createList(self._formato_lista())
                elif cursor.block().textList() is not None:
                    # riga vuota o di proseguimento: resta SENZA pallino
                    self._togli_dalla_lista(cursor)
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.edit.setTextCursor(cursor)
        finally:
            self._in_sync = False

    def _gestisci_backspace(self):
        """Backspace sull'inizio di un elemento puntato: cancella davvero
        la riga (vuota eliminata, oppure riga unita alla precedente, oppure
        tolto il pallino quando è il primo elemento)."""
        cursor = self.edit.textCursor()
        blocco = cursor.block()
        # Solo se il cursore è all'inizio di un elemento della lista
        if not cursor.atBlockStart() or blocco.textList() is None:
            return False

        primo_blocco = blocco == blocco.document().begin()
        if blocco.text() == "":
            if primo_blocco:
                if not blocco.next().isValid():
                    # Primo elemento vuoto e unico: toglie il pallino
                    self._in_sync = True
                    try:
                        self._togli_dalla_lista(cursor)
                    finally:
                        self._in_sync = False
                    return True
                # Primo elemento vuoto seguito da altre righe: elimina la
                # riga vuota (sparisce davvero, niente pallino fantasma)
                sel = self.edit.textCursor()
                sel.setPosition(blocco.position())
                sel.setPosition(blocco.next().position(), QTextCursor.MoveMode.KeepAnchor)
                self._in_sync = True
                try:
                    sel.removeSelectedText()
                finally:
                    self._in_sync = False
                return True
            # Elemento vuoto non primo: lo elimina unendo al precedente
            cursor.deletePreviousChar()
            return True

        if primo_blocco:
            # Primo elemento con testo: toglie il pallino così il testo può
            # essere cancellato con un successivo Backspace (altrimenti la
            # Backspace a inizio elenco non farebbe nulla).
            self._in_sync = True
            try:
                self._togli_dalla_lista(cursor)
            finally:
                self._in_sync = False
            return True

        # Elemento non vuoto: lo unisce alla riga precedente
        cursor.deletePreviousChar()
        return True

    def _gestisci_delete(self):
        """Canc (Delete) in fondo a un elemento puntato: unisce/elimina
        l'elemento successivo invece di non fare nulla."""
        cursor = self.edit.textCursor()
        blocco = cursor.block()
        if blocco.textList() is None or not cursor.atBlockEnd():
            return False
        successivo = blocco.next()
        if not successivo.isValid():
            return False
        cursor.deleteChar()
        return True

    def eventFilter(self, obj, event):
        """Intercetta Invio, Backspace e Canc per far funzionare la lista come in un editor vero."""
        if self.edit.isReadOnly():
            return False
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier | Qt.AltModifier):
                return False
            cursor = self.edit.textCursor()
            blocco = cursor.block()
            if blocco.textList() is not None:
                # Su un elemento vuoto in coda Invio non deve far uscire
                # dalla lista: continua con un nuovo pallino.
                if blocco.text() == "" and not blocco.next().isValid():
                    cursor.insertBlock()
                    return True
                return False  # comportamento Qt: nuovo elemento puntato
            # Fuori da una lista: crea l'elemento puntato
            cursor.createList(self._formato_lista())
            return True
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key_Backspace:
            return self._gestisci_backspace()
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key_Delete:
            return self._gestisci_delete()
        return super().eventFilter(obj, event)

    def _sincronizza_elenco(self):
        """Appena l'utente scrive in un blocco che non è elenco, lo rende puntato.
        Se il testo inizia con un '•' scritto a mano (es. nota caricata o
        incollata), il pallino viene tolto dal testo per non mostrare un doppio
        pallino (quello della lista + quello letterale)."""
        if self._in_sync or self.edit.isReadOnly():
            return
        self._in_sync = True
        try:
            cursor = self.edit.textCursor()
            blocco = cursor.block()
            if blocco.isValid() and blocco.textList() is None and self.edit.toPlainText() != "":
                testo = blocco.text()
                if testo.lstrip().startswith("•"):
                    pulito = self._togli_pallino(testo)
                    if pulito != testo:
                        sel = self.edit.textCursor()
                        sel.setPosition(blocco.position())
                        sel.setPosition(
                            blocco.position() + len(testo),
                            QTextCursor.MoveMode.KeepAnchor,
                        )
                        sel.removeSelectedText()
                        sel.insertText(pulito)
                cursor.createList(self._formato_lista())
        finally:
            self._in_sync = False


def abilita_auto_puntini(edit: QTextEdit):
    """Nel campo nota passato: appena si inizia a scrivere compare '• ' davanti
    al testo e ogni Invio aggiunge un nuovo puntino sulla riga successiva.
    Shift+Invio continua a fare il semplice a-capo senza puntino. Le righe che
    vanno a capo da sole restano allineate dopo il pallino (elenco vero)."""
    if edit is not None:
        edit._campo_nota_puntinato = _CampoNotaPuntinato(edit)


def testo_campo_nota_semplice(edit: QTextEdit) -> str:
    """Converte il contenuto del campo nota (che ora è una lista vera) nel
    formato semplice '• ' che viene salvato nel database: ogni elemento della
    lista viene ripristinato con il suo pallino davanti, mentre le righe di
    proseguimento (Shift+Invio) restano senza pallino."""
    pezzi = []
    blocco = edit.document().begin()
    while blocco.isValid():
        testo = blocco.text().replace("\u2028", "\n")
        if blocco.textList() is not None:
            testo = _CampoNotaPuntinato._togli_pallino(testo)
            if testo.strip():
                pezzi.append("• " + testo)
            else:
                pezzi.append("• ")
        else:
            pezzi.append(testo)
        blocco = blocco.next()
    return "\n".join(pezzi)


def testo_con_puntini(testo):
    """Prefissa '• ' alle righe non vuote che non iniziano già con un puntino,
    così il testo del campo nota diventa un elenco puntato."""
    righe = []
    for riga in str(testo).split("\n"):
        if riga.strip() and not riga.lstrip().startswith("•"):
            righe.append("• " + riga)
        else:
            righe.append(riga)
    return "\n".join(righe)


def prima_riga_puntata(testo):
    """Assicura che il testo della nota inizi con '• ' (prima riga puntata),
    e che tutte le righe abbiano il puntino. Texto vuoto → '• '."""
    t = testo_con_puntini(str(testo).strip())
    return t if t else "• "


class _ToggleDeselezionaRiga(QObject):
    """Click sulla riga: la seleziona per intero, oppure la deseleziona se era già scelta.

    Le altre righe restano come sono. Il doppio clic viene intercettato qui,
    perché il clic singolo è consumato e il segnale della tabella non arriva
    in modo affidabile."""

    def __init__(
        self,
        table,
        riga_selezionabile=None,
        on_double_click=None,
        lascia_nativo=None,
        on_double_click_cella=None,
        gruppo_righe=None,
        dopo_selezione=None,
        colonne_doppio_senza_selezione=None,
    ):
        super().__init__(table)
        self.table = table
        self.riga_selezionabile = riga_selezionabile
        self.on_double_click = on_double_click
        self.on_double_click_cella = on_double_click_cella
        self.lascia_nativo = lascia_nativo
        self.gruppo_righe = gruppo_righe
        self.dopo_selezione = dopo_selezione
        self.colonne_doppio_senza_selezione = set(colonne_doppio_senza_selezione or ())
        self.pressed_row_was_selected = False
        self._attesa = None
        self._ultimo_doppio = None
        self._dentro_doppio = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.annulla_clic_in_attesa)
        table.viewport().installEventFilter(self)
        table._toggle_deseleziona_riga = self

    def annulla_clic_in_attesa(self):
        """Il clic è già stato applicato. Qui si dimentica solo che poteva essere un doppio clic."""
        self._attesa = None
        self._timer.stop()

    def conferma_clic_in_attesa(self):
        """La riga è già selezionata: non si aspetta oltre."""
        self.annulla_clic_in_attesa()

    def _righe_gruppo(self, row):
        if self.gruppo_righe is not None:
            return list(self.gruppo_righe(row) or [row])
        return [row]

    def _applica_selezione(self, row):
        modello = self.table.selectionModel()
        if modello is None:
            return
        indice = self.table.model().index(row, 0)
        gia_scelta = modello.isRowSelected(row, indice.parent())
        self._imposta_selezione(row, not gia_scelta)

    def _imposta_selezione(self, row, selezionata):
        modello = self.table.selectionModel()
        if modello is None:
            return
        indice = self.table.model().index(row, 0)
        if modello.isRowSelected(row, indice.parent()) == selezionata:
            return
        self.pressed_row_was_selected = not selezionata
        flag = QItemSelectionModel.Rows
        flag |= QItemSelectionModel.Select if selezionata else QItemSelectionModel.Deselect
        modello.blockSignals(True)
        for riga in self._righe_gruppo(row):
            modello.select(self.table.model().index(riga, 0), flag)
        modello.blockSignals(False)
        if self.dopo_selezione is not None:
            self.dopo_selezione()

    def _esegui_doppio_click(self, row, col):
        if self._dentro_doppio:
            return
        adesso = int(QDateTime.currentMSecsSinceEpoch())
        ultimo = self._ultimo_doppio
        if (
            ultimo is not None
            and ultimo[0] == row
            and ultimo[1] == col
            and adesso - ultimo[2] < QApplication.doubleClickInterval()
        ):
            return
        self._dentro_doppio = True
        self._ultimo_doppio = (row, col, adesso)
        try:
            if (
                col in self.colonne_doppio_senza_selezione
                and self._attesa is not None
                and self._attesa[0] == row
                and self._attesa[1] == col
            ):
                self._imposta_selezione(row, self._attesa[2])
            self.annulla_clic_in_attesa()
            if self.on_double_click_cella is not None and self.on_double_click_cella(row, col):
                return
            if self.on_double_click is not None:
                self.on_double_click(row)
        finally:
            self._dentro_doppio = False
            self._ultimo_doppio = (row, col, int(QDateTime.currentMSecsSinceEpoch()))

    def _premi_subito(self, row, col):
        """La riga si seleziona al primo clic. Il doppio clic su Note o Prezzo annulla quel cambio."""
        if (
            col in self.colonne_doppio_senza_selezione
            and self._attesa is not None
            and self._attesa[0] == row
            and self._attesa[1] == col
        ):
            self._esegui_doppio_click(row, col)
            return
        era = False
        if col in self.colonne_doppio_senza_selezione:
            modello = self.table.selectionModel()
            if modello is not None:
                era = modello.isRowSelected(row, self.table.model().index(row, 0).parent())
        self._applica_selezione(row)
        if col in self.colonne_doppio_senza_selezione:
            self._attesa = (row, col, era)
            self._timer.start(QApplication.doubleClickInterval())
        else:
            self.annulla_clic_in_attesa()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            index = self.table.indexAt(pos)
            if index.isValid() and self.lascia_nativo is not None and self.lascia_nativo(
                index.row(), index.column()
            ):
                self.pressed_row_was_selected = False
                return False
            if index.isValid():
                row, col = index.row(), index.column()
                if self.riga_selezionabile is not None and not self.riga_selezionabile(row):
                    self.annulla_clic_in_attesa()
                    self.pressed_row_was_selected = False
                    return False
                self._premi_subito(row, col)
                event.accept()
                return True
            self.annulla_clic_in_attesa()
        elif event.type() == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
            index = self.table.indexAt(event.position().toPoint())
            if index.isValid():
                row, col = index.row(), index.column()
                if self.riga_selezionabile is not None and not self.riga_selezionabile(row):
                    return False
                if col in self.colonne_doppio_senza_selezione or (
                    self.on_double_click_cella is not None or self.on_double_click is not None
                ):
                    self._esegui_doppio_click(row, col)
                    event.accept()
                    return True
        return False


def abilita_toggle_deseleziona_riga(
    table,
    riga_selezionabile=None,
    on_double_click=None,
    lascia_nativo=None,
    on_double_click_cella=None,
    gruppo_righe=None,
    dopo_selezione=None,
    colonne_doppio_senza_selezione=None,
):
    """Un clic seleziona l'intera riga, il riclicco la deseleziona, senza toccare le altre.

    `riga_selezionabile(row)` dice se la riga è gestita dal toggle.
    `gruppo_righe(row)` elenca le righe da accendere o spegnere insieme.
    `on_double_click(row)` apre la modifica. `on_double_click_cella(row, column)`
    gestisce lei il doppio clic se restituisce True (es. la colonna Prezzo).
    `colonne_doppio_senza_selezione` sono le colonne il cui doppio clic non seleziona la riga.
    """
    return _ToggleDeselezionaRiga(
        table,
        riga_selezionabile,
        on_double_click,
        lascia_nativo,
        on_double_click_cella,
        gruppo_righe,
        dopo_selezione,
        colonne_doppio_senza_selezione,
    )


class _DeselezionaAlClic(QObject):
    """Un clic in qualsiasi punto dell'applicazione toglie la selezione delle tabelle."""

    def __init__(self, tabelle, pulsanti):
        super().__init__(tabelle[0] if tabelle else None)
        self.tabelle = list(tabelle)
        self.pulsanti = list(pulsanti)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def _dentro(self, obj, widget):
        w = obj
        while w is not None:
            if w is widget:
                return True
            w = w.parentWidget() if isinstance(w, QWidget) else None
        return False

    def _clic_su_riga(self, obj, event):
        for tabella in self.tabelle:
            if obj is tabella or obj is tabella.viewport():
                punto = tabella.viewport().mapFromGlobal(event.globalPosition().toPoint())
                if tabella.indexAt(punto).isValid():
                    return True
        return False

    def eventFilter(self, obj, event):
        if (
            event.type() != QEvent.Type.MouseButtonPress
            or event.button() != Qt.MouseButton.LeftButton
            or not isinstance(obj, QWidget)
            or click_in_finestra_modale(obj)
        ):
            return False
        if any(self._dentro(obj, pulsante) for pulsante in self.pulsanti):
            for tabella in self.tabelle:
                toggle = getattr(tabella, "_toggle_deseleziona_riga", None)
                if toggle is not None:
                    toggle.conferma_clic_in_attesa()
            return False
        if self._clic_su_riga(obj, event):
            return False
        # Dopo il clic: togliere la selezione nel mezzo del pressione fa
        # comparire e sparire la tendina o il calendario appena aperti.
        QTimer.singleShot(0, self._togli_selezione)
        return False

    def _togli_selezione(self):
        for tabella in list(self.tabelle):
            if not isValid(tabella):
                continue
            toggle = getattr(tabella, "_toggle_deseleziona_riga", None)
            if toggle is not None:
                toggle.annulla_clic_in_attesa()
            modello = tabella.selectionModel()
            if modello is not None and modello.hasSelection():
                deseleziona_tabella(tabella)


def installa_deselezione_al_clic(tabelle, pulsanti):
    """Selezione tolta con un clic fuori dalle righe, in qualunque punto del programma.

    I pulsanti indicati tengono la selezione, perché il loro clic deve ancora leggerla.
    """
    return _DeselezionaAlClic(tabelle, pulsanti)


def deseleziona_tabella(table):
    """Toglie la selezione e l'evidenziazione della riga corrente."""
    try:
        table.clearSelection()
        modello = table.selectionModel()
        if modello is not None:
            modello.clearCurrentIndex()
        table.setCurrentCell(-1, -1)
    except Exception:
        try:
            table.clearSelection()
        except Exception:
            pass


def click_in_finestra_modale(widget):
    """True se il widget cliccato appartiene alla finestra modale attiva."""
    app = QApplication.instance()
    if app is None or widget is None:
        return False
    modale = app.activeModalWidget()
    if modale is None:
        return False
    w = widget
    while w is not None:
        if w is modale:
            return True
        w = w.parentWidget() if isinstance(w, QWidget) else None
    return False


def normalizza_nota(testo):
    """Pulisce il testo della nota prima del salvataggio: mantiene i puntini,
    ma elimina le righe vuote finali e il '• ' finale vuoto sporgente."""
    righe = [r.rstrip() for r in str(testo).split("\n")]
    # Rimuove righe vuote / solo "•" finali
    while righe and not righe[-1].strip():
        righe.pop()
    while righe and righe[-1].strip() == "•":
        righe.pop()
    # Rimuove righe vuote iniziali
    while righe and not righe[0].strip():
        righe.pop(0)
    if not righe:
        return ""
    return "\n".join(righe)


def finestra_principale(widget):
    """La finestra che tiene l'elenco degli appuntamenti già letti."""
    while widget is not None:
        if hasattr(widget, "unisci_appuntamento_locale"):
            return widget
        widget = widget.parent()
    return None
