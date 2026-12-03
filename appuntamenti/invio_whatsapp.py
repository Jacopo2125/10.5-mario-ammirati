"""Apre WhatsApp, scrive il messaggio nella chat e lo invia."""

import ctypes
from ctypes import wintypes
import os
import re
import sys
import threading
import time
import unicodedata

from PySide6.QtWidgets import QApplication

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
_bozza_gia_scritta = None
_casella_pronta = None
_casella_svuotata = False
_stato_casella = "sconosciuta"
_fondo_cache = None


def _occupa_invio_whatsapp():
    """Segna che un invio è in corso, anche per l'altro programma aperto."""
    if os.name != "nt":
        return
    global _invii_whatsapp_aperti, _mutex_invio_whatsapp
    _invii_whatsapp_aperti += 1
    if _invii_whatsapp_aperti > 1:
        return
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


def _libera_invio_whatsapp():
    global _invii_whatsapp_aperti, _mutex_invio_whatsapp
    if _invii_whatsapp_aperti > 0:
        _invii_whatsapp_aperti -= 1
    if _invii_whatsapp_aperti > 0:
        return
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
    global _lotto_whatsapp
    try:
        if _lotto_whatsapp > 0:
            _lotto_whatsapp -= 1
            try:
                if _lotto_whatsapp == 0:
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
            if sys.platform == "darwin":
                return _invia_con_whatsapp_mac(numero, testo, progresso)
            return _invia_con_whatsapp_desktop(numero, testo, progresso)
        apri_lotto_whatsapp()
        try:
            return _invia_con_whatsapp_web(numero, testo, progresso)
        finally:
            chiudi_lotto_whatsapp()
    except Exception:
        return False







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
        elif _whatsapp_sopra and not _blocco_nascondi:
            _sposta_whatsapp_fuori_schermo(_whatsapp_sopra, fuoco=False)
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
_nascondi_whatsapp = False
_thread_nascondi = None
_thread_riapertura = None
_nascosto_fino = 0.0
_finestra_da_ripristinare = None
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



def _inizia_app_dietro():
    """WhatsApp va davanti. La finestra del programma resta chiudibile con la X."""
    global _app_dietro
    _app_dietro = True
    _metti_app_dietro()



def _metti_app_dietro():
    """Il programma resta aperto, nella stessa posizione. Davanti ci va solo WhatsApp."""
    return


def _ripristina_finestre():
    """L'invio è finito: il programma è rimasto dov'era e WhatsApp si chiude."""
    global _app_dietro, _flag_originali, _whatsapp_sopra
    if _lotto_whatsapp == 0:
        _termina_sessione_whatsapp_desktop()
    _app_dietro = False
    _flag_originali = []
    _whatsapp_sopra = None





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
    """Legge gli appunti dal sistema."""
    return _appunti_win32_leggi()


def _appunti_scrivi(testo):
    _appunti_win32_scrivi(testo)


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





def _accesso_desktop_whatsapp_pronto():
    """Se la casella c'è, l'accesso è già fatto. La scansione intera resta solo per il login."""
    global _ultimo_motivo_invio
    bozza = _leggi_bozza_whatsapp()
    if bozza == "VUOTA" or str(bozza).startswith("BOZZA:"):
        return True
    schermo = _leggi_schermata_whatsapp_windows()
    if not _testo_e_accesso(schermo):
        return True
    _ultimo_motivo_invio = "Apri WhatsApp manualmente e completa l'accesso prima di riprovare."
    return False



def _testo_bozza():
    """BOZZA: se il messaggio è nella casella in basso, VUOTA se quella casella è leggibile e vuota."""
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


def _centro_pulsante(el):
    """Centro del pulsante, solo se è visibile su un monitor."""
    sinistra, alto, destra, basso = _area_elemento(el)
    if destra - sinistra < 8 or basso - alto < 8:
        return None
    x = (sinistra + destra) // 2
    y = (alto + basso) // 2
    if not _coord_sullo_schermo(x, y):
        return None
    return x, y, basso


def _clicca_invia_windows(testo_atteso=None):
    """Preme il pulsante Invia visibile. Non tocca il microfono.

    Restituisce False se il pulsante manca, None se il clic è incerto.
    Restituisce "bozza_diversa" se il testo atteso non è nella casella.
    """
    nomi_invia = ("invia", "send", "invia messaggio", "send message", "invia il messaggio")

    def invoca(el, uia):
        try:
            if not el.CurrentIsEnabled:
                return False
            grezzo = el.GetCurrentPattern(uia.UIA_InvokePatternId)
            pattern = grezzo.QueryInterface(uia.IUIAutomationInvokePattern)
        except Exception:
            return False
        try:
            pattern.Invoke()
        except Exception:
            return None
        return True

    def premi(el, uia):
        centro = _centro_pulsante(el)
        if centro is not None:
            _clicca_breve(centro[0], centro[1])
            return True
        return invoca(el, uia)

    def raccogli(lista, candidati):
        for indice in range(int(lista.Length)):
            pulsante = lista.GetElement(indice)
            try:
                nome = str(pulsante.CurrentName or "").strip().lower()
            except Exception:
                continue
            if nome not in nomi_invia:
                continue
            centro = _centro_pulsante(pulsante)
            if centro is None:
                candidati.append((0, pulsante))
                continue
            candidati.append((centro[2], pulsante))

    def calcolo(auto, uia):
        tipo = auto.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId,
            getattr(uia, "UIA_ButtonControlTypeId", 50000),
        )
        filtro_nome = None
        for nome in ("Invia", "Send", "Invia messaggio", "Send message", "Invia il messaggio"):
            condizione = auto.CreatePropertyCondition(uia.UIA_NamePropertyId, nome)
            filtro_nome = condizione if filtro_nome is None else auto.CreateOrCondition(filtro_nome, condizione)
        mirato = auto.CreateAndCondition(tipo, filtro_nome)
        candidati = []
        for hwnd in _finestre_ui_whatsapp():
            try:
                win = auto.ElementFromHandle(int(hwnd))
                lista = win.FindAll(uia.TreeScope_Descendants, mirato)
            except Exception:
                continue
            raccogli(lista, candidati)
        if not candidati:
            for hwnd in _finestre_ui_whatsapp():
                try:
                    win = auto.ElementFromHandle(int(hwnd))
                    lista = win.FindAll(uia.TreeScope_Descendants, tipo)
                except Exception:
                    continue
                raccogli(lista, candidati)
        if not candidati:
            return False
        # Il tasto della casella sta in basso. Quelli dei menu stanno più in alto.
        _basso, pulsante = max(candidati, key=lambda voce: voce[0])
        return premi(pulsante, uia)

    if testo_atteso is not None and not _bozza_contiene_messaggio(
        _leggi_bozza_whatsapp(), testo_atteso
    ):
        return "bozza_diversa"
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

    if not azioni:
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
    """Non copia la casella: il messaggio nuovo arriva dal link, non dagli appunti."""
    return False


def _premi_tasto_windows(vk):
    try:
        _invia_input_windows([(vk, True)])
        time.sleep(0.02)
        _invia_input_windows([(vk, False)])
    finally:
        _rilascia_tasti_windows(vk)
    QApplication.processEvents()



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


def _clicca_subito(x, y):
    """Un clic, senza le attese del clic normale."""
    user32 = _user32()
    if not _coord_sullo_schermo(x, y):
        return False
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.015)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    return True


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



def _leggi_casella_vera():
    """Legge la casella. None se la copia non è partita e sono rimasti gli appunti di controllo."""
    _appunti_scrivi(_SENTINELLA_APPUNTI)
    if not _copia_casella_windows():
        return None
    letto = _appunti_windows() or ""
    if letto == _SENTINELLA_APPUNTI:
        return None
    return letto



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





def _percorso_whatsapp_mac():
    """Cartella di WhatsApp sul Mac, oppure stringa vuota se non è installato."""
    candidati = (
        "/Applications/WhatsApp.app",
        os.path.expanduser("~/Applications/WhatsApp.app"),
    )
    for percorso in candidati:
        if os.path.isdir(percorso):
            return percorso
    return ""


def _osascript_mac(script):
    """Esegue uno script di macOS. Ritorna riuscito, testo letto, errore."""
    import subprocess

    try:
        risultato = subprocess.run(
            ["osascript", "-"],
            input=script,
            text=True,
            capture_output=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as errore:
        return False, "", str(errore)
    return risultato.returncode == 0, (risultato.stdout or "").strip(), (risultato.stderr or "").strip()


def _accesso_mac_negato(errore):
    testo = str(errore or "").lower()
    return "not allowed" in testo or "1002" in testo or "-25211" in testo or "assistive" in testo


def _motivo_accesso_mac():
    return (
        "In Impostazioni di Sistema, Privacy e sicurezza, Accessibilità, "
        "attiva 10.5 Mario Ammirati. Poi riprova l'invio."
    )


_SCRIPT_LEGGI_CASELLA_MAC = """
tell application "System Events"
    if not (exists process "WhatsApp") then
        return "ASSENTE"
    end if
    tell process "WhatsApp"
        set frontmost to true
        if (count of windows) is 0 then
            return "SENZA_FINESTRA"
        end if
        set trovati to {}
        set tutti to entire contents of window 1
        repeat with el in tutti
            try
                if role of el is "AXTextArea" or role of el is "AXTextField" then
                    set v to (value of el) as text
                    if v is not missing value and v is not "" then set end of trovati to v
                end if
            end try
        end repeat
        set AppleScript's text item delimiters to linefeed
        return trovati as text
    end tell
end tell
"""

_SCRIPT_INVIO_MAC = """
tell application "System Events"
    tell process "WhatsApp"
        set frontmost to true
        keystroke return
    end tell
end tell
"""


def _casella_mac_ha_messaggio(letto, testo):
    """Vero se uno dei campi di WhatsApp contiene solo questo messaggio."""
    atteso = " ".join(_normalizza_testo(_senza_pittogrammi(testo)).split())
    if not atteso or not str(letto or "").strip():
        return False
    if letto in ("ASSENTE", "SENZA_FINESTRA"):
        return False
    for pezzo in str(letto).splitlines():
        candidato = " ".join(_normalizza_testo(_senza_pittogrammi(pezzo)).split())
        if candidato == atteso:
            return True
    return _bozza_contiene_messaggio("BOZZA:" + str(letto), testo)


def _invia_con_whatsapp_mac(numero, testo, progresso=None):
    """Apre WhatsApp sul Mac con il messaggio già scritto, lo controlla e preme Invio."""
    global _ultimo_motivo_invio
    import subprocess
    from urllib.parse import quote

    if progresso:
        progresso(0.12)
    indirizzo = "whatsapp://send?phone={numero}&text={testo}".format(
        numero=numero,
        testo=quote(_testo_per_link_whatsapp(testo), safe=""),
    )
    try:
        apertura = subprocess.run(["open", indirizzo], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        _ultimo_motivo_invio = "WhatsApp non si è aperto."
        return False
    if apertura.returncode != 0:
        _ultimo_motivo_invio = "WhatsApp non si è aperto."
        return False

    fine = time.monotonic() + 15
    while time.monotonic() < fine:
        if progresso:
            progresso(0.4)
        ok, letto, errore = _osascript_mac(_SCRIPT_LEGGI_CASELLA_MAC)
        if not ok and _accesso_mac_negato(errore):
            _ultimo_motivo_invio = _motivo_accesso_mac()
            return False
        if ok and _casella_mac_ha_messaggio(letto, testo):
            break
        time.sleep(0.4)
    else:
        _ultimo_motivo_invio = "WhatsApp si è aperto ma il messaggio non è nella casella."
        return False

    if progresso:
        progresso(0.75)
    ok, _, errore = _osascript_mac(_SCRIPT_INVIO_MAC)
    if not ok:
        _ultimo_motivo_invio = (
            _motivo_accesso_mac() if _accesso_mac_negato(errore)
            else "WhatsApp non ha accettato il tasto Invio."
        )
        return False

    fine = time.monotonic() + 5
    while time.monotonic() < fine:
        ok, letto, errore = _osascript_mac(_SCRIPT_LEGGI_CASELLA_MAC)
        if not ok and _accesso_mac_negato(errore):
            _ultimo_motivo_invio = _motivo_accesso_mac()
            return False
        if ok and not _casella_mac_ha_messaggio(letto, testo):
            if progresso:
                progresso(0.95)
            return True
        time.sleep(0.35)
    _ultimo_motivo_invio = "WhatsApp non ha confermato l'invio dalla chat."
    return False


def _whatsapp_desktop_disponibile():
    """Vero se su questo computer è installato WhatsApp Desktop."""
    if sys.platform == "darwin":
        return bool(_percorso_whatsapp_mac())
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


def _testo_per_link_whatsapp(testo):
    """A capo solo come fine riga. Il ritorno a capo di Windows, nel link, diventa §."""
    return str(testo or "").replace("\r\n", "\n").replace("\r", "\n")


def _apri_url_whatsapp(base, numero, testo):
    from urllib.parse import quote
    # Il + va scritto come %2B: nel link di WhatsApp un + da solo diventa uno spazio.
    testo_link = _testo_per_link_whatsapp(testo)
    indirizzo = f"{base}?phone={numero}&text={quote(testo_link, safe='')}"
    import ctypes
    from ctypes import wintypes

    shell = ctypes.windll.shell32
    shell.ShellExecuteW.argtypes = [
        wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR,
        wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int,
    ]
    shell.ShellExecuteW.restype = ctypes.c_void_p
    # Attiva la finestra: senza questo WhatsApp salva la bozza e resta sulla lista chat.
    global _casella_pronta
    _casella_pronta = None
    esito = int(shell.ShellExecuteW(None, "open", indirizzo, None, None, 1) or 0)
    if esito <= 32:
        return False
    if _nascondi_whatsapp:
        for hwnd in list(_finestre_con_whatsapp()) + _finestre_pagina_whatsapp():
            _parcheggi_finestra_whatsapp(hwnd)
    return True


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


def _titolo_e_whatsapp(titolo):
    """Solo WhatsApp vero, non ogni finestra che nomina WhatsApp nel titolo."""
    valore = str(titolo or "").strip()
    return bool(
        re.fullmatch(
            r"(?:\(\d+\)\s*)?whatsapp(?:\s*\(\d+\))?",
            valore,
            re.IGNORECASE,
        )
    )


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
    if not hwnd:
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
    if not hwnd:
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
        if _e_webview_whatsapp(hwnd) and _titolo_e_whatsapp(_titolo_finestra(hwnd)):
            trovate.append(hwnd)
        return True

    user32.EnumWindows(_user32.tipo_enum(callback), 0)
    return trovate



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

    if not _nascondi_whatsapp or not hwnd:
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
    if not hwnd:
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
        titolo = _titolo_finestra(hwnd)
        if (
            _titolo_e_whatsapp(titolo)
            and "gdi+" not in titolo.lower()
            and not _e_webview_whatsapp(hwnd)
        ):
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
    """Rimette in vista cornice e pagina, anche se il link le ha parcheggiate fuori."""
    if not _nascondi_whatsapp:
        finestre = _finestre_ui_whatsapp()
        if any(hwnd and _finestra_fuori_schermo(hwnd) for hwnd in finestre):
            _riporta_whatsapp_sul_posto()
        elif finestre:
            _rendi_finestra_whatsapp_visibile(finestre[0])
        return
    for hwnd in _finestre_ui_whatsapp():
        _sposta_whatsapp_fuori_schermo(hwnd, fuoco=False)



def _chiudi_finestre_whatsapp():
    """Chiude la finestra intera a invii finiti. La pagina da sola non si chiude: resterebbe bianca."""
    _chiudi_sessione_web()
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
            if _finestre_con_whatsapp() or _whatsapp_sopra:
                _ripristina_campo_testo_vuoto(_whatsapp_sopra)
        _bozza_gia_scritta = None
        _casella_pronta = None
        _chiudi_finestre_whatsapp()
    finally:
        _casella_svuotata = False
        _blocca_cambio_finestra(False)
        _torna_a_chi_cera_davanti()





def _e_finestra_whatsapp(hwnd):
    return _titolo_e_whatsapp(_titolo_finestra(hwnd))


def _rendi_finestra_whatsapp_visibile(hwnd):
    """Toglie il vetro, così si vede la chat e non la pagina bianca."""
    if not hwnd:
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

    user32 = _prepara_vetro_finestre()
    sinistra, alto, destra, basso = _posizione_whatsapp_salvata or (80, 60, 1180, 860)
    larghezza = max(800, destra - sinistra)
    altezza = max(560, basso - alto)
    for hwnd in _finestre_ui_whatsapp():
        _mostra_finestra_whatsapp(hwnd)
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)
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



def _ricorda_chi_e_davanti():
    """Ricorda il programma che l'utente sta usando, prima che parta l'invio."""
    global _finestra_da_ripristinare
    if not _finestra_da_ripristinare:
        hwnd = _user32().GetForegroundWindow()
        if hwnd and not _e_finestra_whatsapp(hwnd):
            _finestra_da_ripristinare = hwnd



def _torna_a_chi_cera_davanti():
    """Ripristina la finestra precedente dopo la chiusura di WhatsApp."""
    global _finestra_da_ripristinare
    if _finestra_da_ripristinare:
        user32 = _prepara_spostamento_finestre()
        hwnd = _finestra_da_ripristinare
        _finestra_da_ripristinare = None
        attiva = user32.GetForegroundWindow()
        if (not attiva or _e_finestra_whatsapp(attiva)) and user32.IsWindow(hwnd):
            # Alza la finestra senza attivarla, lasciando a Windows la gestione del focus.
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)




def _finestra_fuori_schermo(hwnd):
    rettangolo = _rettangolo_finestra(hwnd)
    if rettangolo is None:
        return False
    return not _coord_sullo_schermo(rettangolo.left + 20, rettangolo.top + 20)






def _blocca_cambio_finestra(blocca):
    """Impedisce a WhatsApp di portarsi davanti durante l'invio."""
    from ctypes import wintypes

    user32 = _user32()
    if not getattr(_user32, "blocco_pronto", False):
        user32.LockSetForegroundWindow.argtypes = [wintypes.UINT]
        user32.LockSetForegroundWindow.restype = wintypes.BOOL
        _user32.blocco_pronto = True
    user32.LockSetForegroundWindow(1 if blocca else 2)






def _foto_fondo_subito(hwnd):
    """Foto della finestra. Il pulsante verde sta in basso a destra."""
    import ctypes
    from ctypes import wintypes

    if not hwnd:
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

    salvato = PUNTO()
    user32.GetCursorPos(ctypes.byref(salvato))
    if not _coord_sullo_schermo(x, y):
        return
    global _blocco_nascondi
    blocco_prima = _blocco_nascondi
    _blocco_nascondi = True
    try:
        user32.SetCursorPos(int(x), int(y))
        # Senza questa pausa il clic resta sul punto vecchio e manca il pulsante.
        time.sleep(0.02)
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        user32.mouse_event(0x0004, 0, 0, 0, 0)
    finally:
        _blocco_nascondi = blocco_prima
        user32.SetCursorPos(int(salvato.x), int(salvato.y))


def _sta_registrando(hwnd):
    """Vero se in basso c'è il pallino rosso della registrazione vocale."""
    if not hwnd:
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


def _fuoco_casella_pronta():
    """Cursore nella casella appena letta, senza cercarla di nuovo e senza clic."""
    def calcolo(auto, uia):
        global _casella_pronta
        el = _casella_pronta
        if el is None:
            el = _trova_casella_messaggio(auto, uia)
            if el is not None:
                _casella_pronta = el
        if el is None:
            return False
        try:
            el.SetFocus()
            return bool(el.CurrentHasKeyboardFocus)
        except Exception:
            _casella_pronta = None
            return False

    return bool(_sul_filo_automazione(calcolo))


def _senza_pittogrammi(testo):
    """WhatsApp toglie alcune emoji dalla lettura della casella, non dal messaggio."""
    def da_togliere(carattere):
        codice = ord(carattere)
        return (
            0x2600 <= codice <= 0x27BF
            or 0x1F000 <= codice <= 0x1FAFF
            or codice in (0xFE0E, 0xFE0F, 0x200D)
        )

    return "".join(carattere for carattere in str(testo or "") if not da_togliere(carattere))


def _bozza_contiene_messaggio(bozza, testo):
    """Vero se in casella c'è solo questo messaggio, anche se le righe sono unite."""
    if not str(bozza or "").startswith("BOZZA:"):
        return False
    letto = " ".join(_normalizza_testo(_senza_pittogrammi(bozza[6:])).split())
    atteso = " ".join(_normalizza_testo(_senza_pittogrammi(testo)).split())
    return bool(atteso) and letto == atteso


def _aspetta_testo_in_casella(hwnd, secondi, testo=""):
    """Vero appena in casella c'è questo messaggio. Lo legge, non lo copia."""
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
        _attesa_invio(0.04)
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
    """Una sola pulizia, se in casella è rimasto un messaggio del salone."""
    global _bozza_gia_scritta
    if not _bozza_nostra_ancora_presente():
        _bozza_gia_scritta = None
        return True
    if _svuota_valore_casella() and not _bozza_nostra_ancora_presente():
        _bozza_gia_scritta = None
        return True
    if hwnd and _whatsapp_ha_il_fuoco(hwnd):
        _fuoco_casella_automazione()
        _premi_con_ctrl_windows(0x41)
        _premi_tasto_windows(0x2E)
    _bozza_gia_scritta = None
    return not _bozza_nostra_ancora_presente()


def _copia_casella_rapida(hwnd):
    """Non copia la casella negli appunti."""
    del hwnd
    return None


def _aspetta_testo_copiato(hwnd, testo, secondi):
    """Attende il messaggio nel campo, senza copiarlo."""
    del hwnd
    return _attendi_bozza(testo, secondi)


def _attendi_bozza(testo, secondi):
    """Attende il testo nella casella. Non clicca e non copia: legge solo il campo."""
    fine = time.monotonic() + secondi
    prossimo_controllo_numero = time.monotonic() + 0.4
    while time.monotonic() < fine:
        if time.monotonic() >= prossimo_controllo_numero:
            prossimo_controllo_numero = time.monotonic() + 0.4
            if _whatsapp_segnala_numero_errato():
                return False
        if _bozza_contiene_messaggio(_leggi_bozza_whatsapp(), testo):
            return True
        time.sleep(0.02)
    return _bozza_contiene_messaggio(_leggi_bozza_whatsapp(), testo)


def _punto_casella():
    """Centro della casella, se la chat è aperta."""
    def calcolo(auto, uia):
        el = _casella_pronta or _trova_casella_messaggio(auto, uia) or _elemento_campo_basso(auto, uia)
        if el is None:
            return None
        sinistra, alto, destra, basso = _area_elemento(el)
        if destra - sinistra < 40 or basso - alto < 12:
            return None
        return ((sinistra + destra) / 2, (alto + basso) / 2)

    return _sul_filo_automazione(calcolo)


def _assicurati_whatsapp_visibile(hwnd):
    """Una finestra ridotta a icona non riceve il testo del link."""
    if not hwnd:
        return
    user32 = _user32()
    if user32.IsIconic(hwnd) or _finestra_fuori_schermo(hwnd):
        _riporta_whatsapp_sul_posto()
        _porta_fuoco_whatsapp(hwnd)


def _testo_bozza_normalizzato(bozza):
    if not str(bozza or "").startswith("BOZZA:"):
        return ""
    return " ".join(_normalizza_testo(_senza_pittogrammi(bozza[6:])).split())


def _attendi_messaggio_in_casella(testo, secondi):
    """True appena in casella c'è questo messaggio.

    Se compare un altro testo, esce con «diversa» senza aspettare tutto il tempo.
    """
    fine = time.monotonic() + secondi
    prossimo_controllo_numero = time.monotonic() + 0.25
    atteso = " ".join(_normalizza_testo(_senza_pittogrammi(testo)).split())
    while time.monotonic() < fine:
        if time.monotonic() >= prossimo_controllo_numero:
            prossimo_controllo_numero = time.monotonic() + 0.35
            if _whatsapp_segnala_numero_errato():
                return False
        bozza = _leggi_bozza_whatsapp()
        if _bozza_contiene_messaggio(bozza, testo):
            return True
        letto = _testo_bozza_normalizzato(bozza)
        if letto and atteso and not atteso.startswith(letto):
            return "diversa"
        time.sleep(0.02)
    if _bozza_contiene_messaggio(_leggi_bozza_whatsapp(), testo):
        return True
    return False


def _apri_chat_con_testo(hwnd, numero, testo, link_gia_aperto=False):
    """Il link apre la chat col messaggio già scritto. Appena coincide, si invia."""
    global _bozza_gia_scritta
    _bozza_gia_scritta = None
    _fase_invio("scrittura")
    esito = _attendi_messaggio_in_casella(testo, 2.0 if link_gia_aperto else 1.0)
    if esito is True:
        _bozza_gia_scritta = (numero, testo)
        return True
    if _whatsapp_segnala_numero_errato():
        return False
    # Ridotta a icona, WhatsApp lascia in casella solo un a capo e il controllo
    # successivo lo scambia per un messaggio diverso.
    _assicurati_whatsapp_visibile(hwnd)
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        return False
    if esito == "diversa":
        _ripristina_campo_testo_vuoto(hwnd)
    if not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    if _attendi_messaggio_in_casella(testo, 2.0) is True:
        _bozza_gia_scritta = (numero, testo)
        return True
    return False


def _sostituisci_bozza_desktop(hwnd, numero, testo):
    """Inserisce il messaggio nuovo dal link, senza copiare la bozza di prima."""
    if not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    return _aspetta_testo_in_casella(hwnd, 2.0, testo)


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
        rettangolo.left + int(larghezza * 0.62),
        rettangolo.top + int(altezza * 0.93),
    )


def _messaggio_uscito(hwnd, secondi):
    """Vero se il messaggio non è più in casella. Se la casella non si legge, l'Invio vale."""
    global _casella_svuotata
    del hwnd

    limite = time.monotonic() + secondi
    visto_bozza = False
    while time.monotonic() < limite:
        letto = str(_leggi_bozza_whatsapp() or "")
        if letto == "VUOTA":
            _casella_svuotata = True
            return True
        if letto.startswith("BOZZA:"):
            visto_bozza = True
        time.sleep(0.06)
    if not visto_bozza:
        _casella_svuotata = True
        return True
    return False


def _bozza_sparita(hwnd, secondi):
    """True quando la casella non contiene più il messaggio da inviare."""
    global _fondo_cache
    limite = time.monotonic() + secondi
    while time.monotonic() < limite:
        letto = str(_leggi_bozza_whatsapp() or "")
        if letto == "VUOTA":
            return True
        if not letto:
            # La casella non si legge: se non c'è più il pulsante verde, il testo è partito.
            _fondo_cache = None
            if not _punto_invio_verde(hwnd):
                return True
        time.sleep(0.06)
    return False


def _bozza_ancora_da_inviare(hwnd, testo):
    """True solo se il nostro messaggio è ancora in casella: così non si invia due volte."""
    global _fondo_cache
    letto = str(_leggi_bozza_whatsapp() or "")
    if _bozza_contiene_messaggio(letto, testo):
        return True
    if letto == "VUOTA":
        return False
    _fondo_cache = None
    return bool(_punto_invio_verde(hwnd))


def _invia_bozza_con_invio(testo, progresso=None):
    """Porta il cursore nella casella e preme il pulsante Invia di WhatsApp."""
    global _ultimo_motivo_invio, _bozza_gia_scritta, _fondo_cache, _whatsapp_sopra
    _fase_invio("invio")
    if not _whatsapp_sopra:
        _whatsapp_sopra = _finestra_whatsapp()
    _rivela_whatsapp_nascosto()
    hwnd = _whatsapp_sopra or _finestra_whatsapp()
    _whatsapp_sopra = hwnd
    if hwnd:
        _assicurati_whatsapp_visibile(hwnd)
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        _ultimo_motivo_invio = "WhatsApp Desktop ha perso il focus prima dell'invio."
        return False
    _rilascia_modificatori_windows()

    # 1. Il testo è già in casella: Invia si preme subito, senza cercare di nuovo il campo.
    _fondo_cache = None
    esito = _clicca_invia_windows(testo)
    if esito == "bozza_diversa":
        _ultimo_motivo_invio = "Nella casella di WhatsApp c'è un testo diverso da quello da inviare."
        return False
    if esito is True:
        _fase_invio("verifica")
        if _bozza_sparita(hwnd, 1.2):
            _bozza_gia_scritta = None
            if progresso is not None:
                progresso(0.9)
            return True

    # 2. Se il pulsante non c'è o non ha agito, usa il tasto Invio.
    if not _bozza_ancora_da_inviare(hwnd, testo):
        if not _ultimo_motivo_invio:
            _ultimo_motivo_invio = "WhatsApp Desktop non ha confermato l'invio dalla chat."
        return False
    _fuoco_casella_pronta()
    if not _invia_input_windows([(0x0D, True)]):
        _rilascia_tasti_windows(0x0D)
        _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
        return False
    time.sleep(0.03)
    if not _invia_input_windows([(0x0D, False)]):
        _rilascia_tasti_windows(0x0D)
        _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
        return False
    _fase_invio("verifica")
    if _messaggio_uscito(hwnd, 0.9):
        _bozza_gia_scritta = None
        if progresso is not None:
            progresso(0.9)
        return True

    # 3. Il pulsante non ha un nome riconoscibile: clicca quello verde sullo schermo.
    _fondo_cache = None
    if _bozza_ancora_da_inviare(hwnd, testo):
        punto = _punto_invio_verde(hwnd)
        if punto and _coord_sullo_schermo(*punto):
            _clicca_breve(*punto)
            _fondo_cache = None
            if _bozza_sparita(hwnd, 0.9):
                _bozza_gia_scritta = None
                if progresso is not None:
                    progresso(0.9)
                return True
        # Ultima possibilità, solo se la bozza è ancora la nostra.
        if (
            _bozza_ancora_da_inviare(hwnd, testo)
            and _fuoco_casella_automazione(testo, esatto=True)
        ):
            _rilascia_modificatori_windows()
            _premi_tasto_windows(0x0D)
            if _bozza_sparita(hwnd, 0.9):
                _bozza_gia_scritta = None
                if progresso is not None:
                    progresso(0.9)
                return True
    if not _ultimo_motivo_invio:
        _ultimo_motivo_invio = "WhatsApp Desktop non ha confermato l'invio dalla chat."
    return False


def _invia_con_tasto_invio(hwnd, progresso, testo_atteso=None):
    """Il testo è già in casella: Invio parte subito, senza rileggere la finestra."""
    global _ultimo_motivo_invio
    if testo_atteso is not None:
        return _invia_bozza_con_invio(testo_atteso, progresso)
    _fase_invio("invio")
    if _sta_registrando(hwnd):
        _annulla_registrazione(hwnd)
        return False
    if not _leggi_bozza_whatsapp().startswith("BOZZA:") and not _punto_invio_verde(hwnd):
        return False
    if not _whatsapp_ha_il_fuoco(hwnd) and not _porta_fuoco_whatsapp(hwnd):
        return False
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
        _rilascia_modificatori_windows()
        if not _invia_input_windows([(0x0D, True)]):
            _rilascia_tasti_windows(0x0D)
            _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
            return False
        fine_tasto = time.time() + 0.05
        while time.time() < fine_tasto and _leggi_bozza_whatsapp() != "VUOTA":
            time.sleep(0.02)
        if not _invia_input_windows([(0x0D, False)]):
            _rilascia_tasti_windows(0x0D)
            _ultimo_motivo_invio = "Windows non ha completato il comando di tastiera per WhatsApp."
            return False
    _fase_invio("verifica")
    if _messaggio_uscito(hwnd, 0.6):
        if progresso is not None:
            progresso(0.9)
        return True
    return False


def _invia_con_whatsapp_desktop(numero, testo, progresso=None):
    """Apre la chat in WhatsApp Desktop e invia il testo con Invio."""
    _occupa_invio_whatsapp()
    try:
        _inizia_app_dietro()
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
    # Il link porta già il messaggio. Se la finestra è ridotta a icona non lo riceve.
    esistente = _finestra_whatsapp()
    if esistente and (_user32().IsIconic(esistente) or _finestra_fuori_schermo(esistente)):
        _assicurati_whatsapp_visibile(esistente)
    if not _apri_url_whatsapp("whatsapp://send", numero, testo):
        return False
    if progresso:
        progresso(0.18)
    if _whatsapp_segnala_numero_errato():
        _ultimo_motivo_invio = "Questo numero non risulta su WhatsApp."
        return False
    hwnd = _finestra_whatsapp() or _attendi_finestra_whatsapp(8.0, progresso, 0.18, 0.5)
    if not hwnd:
        _rivela_whatsapp_nascosto()
        if not _apri_url_whatsapp("whatsapp://send", numero, testo):
            return False
        hwnd = _attendi_finestra_whatsapp(6.0, progresso, 0.35, 0.5)
    if not hwnd or _whatsapp_segnala_numero_errato():
        if _whatsapp_segnala_numero_errato():
            _ultimo_motivo_invio = "Questo numero non risulta su WhatsApp."
        elif not _ultimo_motivo_invio:
            _ultimo_motivo_invio = "WhatsApp Desktop non si è aperto."
        return False
    _whatsapp_sopra = hwnd
    _rivela_whatsapp_nascosto()
    try:
        if _whatsapp_segnala_numero_errato():
            _ultimo_motivo_invio = "Questo numero non risulta su WhatsApp."
            return False
        if progresso:
            progresso(0.4)
        if not _apri_chat_con_testo(hwnd, numero, testo, link_gia_aperto=True):
            if _whatsapp_segnala_numero_errato():
                _ultimo_motivo_invio = "Questo numero non risulta su WhatsApp."
            elif _accesso_desktop_whatsapp_pronto() and not _ultimo_motivo_invio:
                _ultimo_motivo_invio = "WhatsApp Desktop non ha preparato il messaggio nella chat."
            _ripristina_campo_testo_vuoto(hwnd)
            return False
        if progresso:
            progresso(0.7)
        if not _invia_bozza_con_invio(testo, progresso):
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





def _mostra_whatsapp_sullo_schermo():
    """Mostra la finestra solo per entrare in WhatsApp."""
    from ctypes import wintypes

    user32 = _prepara_spostamento_finestre()
    hwnd = _finestra_whatsapp()
    if not hwnd:
        return
    _mostra_finestra_whatsapp(hwnd)
    _sistema_pagina_davanti()
    user32.SetWindowPos(hwnd, wintypes.HWND(-2), 80, 60, 1100, 800, 0x0040)
    user32.SetForegroundWindow(hwnd)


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
    sistema = "Windows NT 10.0; Win64; x64"
    return (
        "Mozilla/5.0 ({sistema}) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ).format(sistema=sistema)


def _cartella_sessione_whatsapp():
    """Dove tenere i dati del browser: accanto al codice, o nella cartella dell'utente se installato."""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            base = os.path.expanduser("~/Library/Application Support")
        else:
            base = os.environ.get("LOCALAPPDATA") or os.path.join(
                os.path.expanduser("~"), "AppData", "Local"
            )
        return os.path.join(base, "10.5 Mario Ammirati", "whatsapp_session")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "whatsapp_session")


def _apri_browser_web(gestore, visibile):
    """Apre WhatsApp Web. Con l'accesso già fatto non crea nessuna finestra."""
    cartella = _cartella_sessione_whatsapp()
    opzioni = {}
    if sys.platform == "darwin":
        chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.isfile(chrome):
            opzioni["channel"] = "chrome"
    else:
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
    modificatore = "Control"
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
    atteso = " ".join(parole)
    scadenza = time.monotonic() + 4
    while time.monotonic() < scadenza:
        try:
            presente = " ".join((casella.inner_text(timeout=400) or "").split())
        except Exception:
            presente = ""
        if presente == atteso:
            break
        if (
            presente
            and "10.5" in presente
            and atteso not in presente
            and not atteso.startswith(presente)
        ):
            if not _svuota_casella_web(casella):
                return False
            pagina.goto(url, wait_until="domcontentloaded", timeout=20000)
        if not _pausa(0.08):
            return False
    else:
        return False
    segna(0.8)
    casella.press("Enter", timeout=1500)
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

    global _whatsapp_sopra
    _whatsapp_sopra = None

    def segna(frazione):
        if progresso:
            progresso(frazione)

    url = "https://web.whatsapp.com/send?phone={numero}&text={testo}".format(
        numero=numero,
        testo=quote(_testo_per_link_whatsapp(testo)),
    )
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
        titolo = buffer.value.strip()
        if _e_webview_whatsapp(hwnd):
            return True
        if _titolo_e_whatsapp(titolo):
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
    if not hwnd:
        return False
    user32 = _user32()
    attivo = user32.GetForegroundWindow()
    if not attivo:
        return False
    if attivo == hwnd or _e_finestra_whatsapp(attivo):
        return True
    if _e_webview_whatsapp(attivo) and _titolo_e_whatsapp(_titolo_finestra(attivo)):
        return True
    return user32.GetAncestor(attivo, 2) == hwnd


def _porta_fuoco_whatsapp(hwnd):
    """Porta davanti la finestra di WhatsApp, non la pagina interna bianca."""
    import ctypes
    from ctypes import wintypes

    if not hwnd:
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


