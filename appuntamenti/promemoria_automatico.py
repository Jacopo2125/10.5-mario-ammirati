# promemoria_automatico.py
"""Promemoria WhatsApp che parte da solo, anche con la finestra del programma chiusa.

Il messaggio esce 24 ore prima dell'appuntamento.
Se è stato inserito quando mancava meno di 24 ore, resta solo la conferma.
Se il computer era spento, parte appena si riaccende, purché l'appuntamento non sia già iniziato.
"""
import os
import signal
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta

NOME_MUTEX = "Local\\Promemoria105MarioAmmirati"
NOME_SERVIZIO = "it.diecipunto5.promemoria"
ATTESA_CICLO_MS = 30_000
PRIMO_CONTROLLO_MS = 5_000
PAUSA_RIPROVA = timedelta(minutes=10)

_mutex = None
_lock_file = None
_invio_in_corso = False
_prossimo_tentativo = {}
_gia_segnati = set()
_senza_numero = set()
_ultimo_log_db = 0.0
_primo_controllo = True


def momento_invio(inizio, base=None):
    """24 ore prima, solo se l'appuntamento è stato fissato con più di 24 ore.

    Sotto le 24 ore non c'è promemoria: è già partita la conferma o lo spostamento.
    """
    if inizio is None:
        return None
    fra_24 = inizio - timedelta(hours=24)
    if base is None or base < fra_24:
        return fra_24
    return None


def _istante(valore):
    if isinstance(valore, datetime):
        return valore.replace(tzinfo=None)
    testo = str(valore or "").strip().replace("T", " ")
    if not testo:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(testo[:19], fmt)
        except ValueError:
            continue
    return None


def _base_promemoria(app):
    """Da quando si conta: lo spostamento, altrimenti la creazione."""
    return _istante((app or {}).get("promemoria_dal")) or _istante((app or {}).get("creato_il"))


def va_inviato(inizio, adesso, base=None):
    """Vero se l'orario del promemoria è arrivato e l'appuntamento non è ancora iniziato."""
    momento = momento_invio(inizio, base)
    if momento is None:
        return False
    return momento <= adesso < inizio


def _cartella_dati():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.path.expanduser("~/.local/share")
    percorso = os.path.join(base, "10.5 Mario Ammirati")
    os.makedirs(percorso, exist_ok=True)
    return percorso


def _log(testo):
    try:
        percorso = os.path.join(_cartella_dati(), "promemoria.log")
        if os.path.isfile(percorso) and os.path.getsize(percorso) > 400_000:
            with open(percorso, "r", encoding="utf-8", errors="ignore") as handle:
                coda = handle.read()[-100_000:]
            with open(percorso, "w", encoding="utf-8") as handle:
                handle.write(coda.lstrip("\n"))
                if coda and not coda.endswith("\n"):
                    handle.write("\n")
        with open(percorso, "a", encoding="utf-8") as handle:
            handle.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {testo}\n")
    except OSError:
        pass


def _log_db(testo):
    global _ultimo_log_db
    adesso = time.time()
    if _ultimo_log_db and adesso - _ultimo_log_db < 600:
        return
    _ultimo_log_db = adesso
    _log(testo)


def _cartella_progetto():
    from core.percorsi import radice

    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return radice()


def _prepara_cartella_lavoro():
    if getattr(sys, "frozen", False):
        os.chdir(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable))))
        return
    os.chdir(_cartella_progetto())


def _inizio_appuntamento(app):
    from core.db import _hhmm

    testo_data = str((app or {}).get("data_appuntamento") or "")[:10]
    testo_ora = _hhmm((app or {}).get("ora_appuntamento"))
    try:
        return datetime.strptime(f"{testo_data} {testo_ora}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _chiave(app_id, inizio):
    """Il promemoria già mandato vale solo per quel giorno e quell'ora."""
    if inizio is None:
        return (app_id, "")
    return (app_id, inizio.strftime("%Y-%m-%d %H:%M"))


def _gia_inviato(app):
    return (app or {}).get("promemoria_inviato") in (1, True, "1")


def _comando():
    """Programma e cartella con cui il servizio si riavvia all'accesso."""
    if getattr(sys, "frozen", False):
        cartella = os.path.dirname(os.path.abspath(sys.executable))
        return [sys.executable, "--promemoria-automatico"], cartella

    interprete = sys.executable
    if os.name == "nt":
        pythonw = os.path.join(os.path.dirname(interprete), "pythonw.exe")
        if os.path.isfile(pythonw):
            interprete = pythonw
    script = os.path.join(_cartella_progetto(), "main.py")
    return [interprete, script, "--promemoria-automatico"], _cartella_progetto()


def _acquisisci_istanza():
    """Una sola copia del servizio. La seconda si chiude subito."""
    global _mutex, _lock_file
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.GetLastError.restype = ctypes.c_ulong
        kernel32.SetLastError(0)
        _mutex = kernel32.CreateMutexW(None, False, NOME_MUTEX)
        return bool(_mutex) and kernel32.GetLastError() != 183

    import fcntl

    _lock_file = open(os.path.join(_cartella_dati(), "promemoria.lock"), "a+")
    try:
        fcntl.flock(_lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    _lock_file.seek(0)
    _lock_file.truncate()
    _lock_file.write(str(os.getpid()))
    _lock_file.flush()
    return True


def _gia_in_esecuzione():
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.OpenMutexW.restype = ctypes.c_void_p
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel32.OpenMutexW(0x00100000, False, NOME_MUTEX)
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True

    import fcntl

    percorso = os.path.join(_cartella_dati(), "promemoria.lock")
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


def _registra_avvio_windows(comando, cartella):
    startup = os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~"),
        r"Microsoft\Windows\Start Menu\Programs\Startup",
    )
    os.makedirs(startup, exist_ok=True)
    collegamento = os.path.join(startup, "10.5 Promemoria.lnk")
    script = """
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($env:PROMEMORIA_LNK)
$lnk.TargetPath = $env:PROMEMORIA_EXE
$lnk.Arguments = $env:PROMEMORIA_ARGOMENTI
$lnk.WorkingDirectory = $env:PROMEMORIA_CARTELLA
$lnk.WindowStyle = 7
$lnk.Description = 'Promemoria WhatsApp di 10.5'
$lnk.Save()
"""
    ambiente = os.environ.copy()
    ambiente["PROMEMORIA_LNK"] = collegamento
    ambiente["PROMEMORIA_EXE"] = comando[0]
    ambiente["PROMEMORIA_ARGOMENTI"] = subprocess.list2cmdline(comando[1:])
    ambiente["PROMEMORIA_CARTELLA"] = cartella
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=ambiente,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=20,
        check=False,
        creationflags=0x08000000,
    )
    if not os.path.isfile(collegamento):
        raise RuntimeError("Collegamento di avvio non creato")


def _xml(testo):
    return (
        str(testo)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _plist_mac():
    return os.path.expanduser(f"~/Library/LaunchAgents/{NOME_SERVIZIO}.plist")


def _registra_avvio_mac(comando, cartella):
    """Come il collegamento di Windows: all'accesso il promemoria parte da solo."""
    cartella_agenti = os.path.expanduser("~/Library/LaunchAgents")
    os.makedirs(cartella_agenti, exist_ok=True)
    argomenti = "\n".join(f"        <string>{_xml(pezzo)}</string>" for pezzo in comando)
    log = os.path.join(_cartella_dati(), "promemoria.log")
    contenuto = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{NOME_SERVIZIO}</string>
    <key>ProgramArguments</key>
    <array>
{argomenti}
    </array>
    <key>WorkingDirectory</key>
    <string>{_xml(cartella)}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>LimitLoadToSessionType</key>
    <string>Aqua</string>
    <key>ProcessType</key>
    <string>Interactive</string>
    <key>StandardOutPath</key>
    <string>{_xml(log)}</string>
    <key>StandardErrorPath</key>
    <string>{_xml(log)}</string>
</dict>
</plist>
"""
    with open(_plist_mac(), "w", encoding="utf-8") as handle:
        handle.write(contenuto)


def _launchctl(argomenti, registra=True):
    stato = subprocess.run(
        ["launchctl", *argomenti],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if registra and stato.returncode != 0:
        dettaglio = (stato.stderr or stato.stdout or "").strip()
        _log(f"launchctl {' '.join(argomenti)}: {dettaglio or stato.returncode}")
    return stato.returncode == 0


def _servizio_mac_caricato():
    """Vero se il promemoria è già registrato, col comando nuovo o con quello vecchio."""
    if _launchctl(["print", f"gui/{os.getuid()}/{NOME_SERVIZIO}"], registra=False):
        return True
    return _launchctl(["list", NOME_SERVIZIO], registra=False)


def _registra_avvio():
    comando, cartella = _comando()
    if os.name == "nt":
        _registra_avvio_windows(comando, cartella)
    elif sys.platform == "darwin":
        _registra_avvio_mac(comando, cartella)


def _avvia_processo():
    comando, cartella = _comando()
    kwargs = dict(
        args=comando,
        cwd=cartella,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    if os.name == "nt":
        staccato = 0x00000008 | 0x00000200
        try:
            subprocess.Popen(creationflags=staccato | 0x01000000, **kwargs)
        except OSError:
            subprocess.Popen(creationflags=staccato, **kwargs)
        return
    if sys.platform == "darwin":
        _avvia_processo_mac()
        return
    subprocess.Popen(start_new_session=True, **kwargs)


def _avvia_processo_mac():
    """Lo avvia launchd, non la finestra del programma: chiuderla non lo ferma.

    Dal Mac 10.11 in poi si usa bootstrap. Sui Mac più vecchi resta load,
    che quelle versioni conoscono ancora.
    """
    from core.sistema import macos_almeno, versione_macos

    comando, cartella = _comando()
    _registra_avvio_mac(comando, cartella)
    dominio = f"gui/{os.getuid()}"
    etichetta = f"{dominio}/{NOME_SERVIZIO}"
    plist = _plist_mac()
    recente = macos_almeno(10, 11) or not versione_macos()
    if _servizio_mac_caricato():
        if recente:
            _launchctl(["bootout", etichetta], registra=False)
        _launchctl(["unload", "-w", plist], registra=False)
    if recente and _launchctl(["bootstrap", dominio, plist]):
        _launchctl(["enable", etichetta], registra=False)
    else:
        _launchctl(["load", "-w", plist])
    if _gia_in_esecuzione():
        return
    if recente and _launchctl(["kickstart", etichetta], registra=False):
        return
    _launchctl(["start", NOME_SERVIZIO], registra=False)


def assicura_servizio():
    """Registra l'invio all'accesso e lo avvia se non è già in esecuzione."""
    try:
        _registra_avvio()
    except Exception as errore:
        _log(f"Avvio insieme al computer non registrato: {errore}")
    if _gia_in_esecuzione():
        return
    try:
        _avvia_processo()
    except Exception as errore:
        _log(f"Servizio non avviato: {errore}")


def _slot_invariato(app_id, inizio):
    """Falso se, mentre si prepara l'invio, il giorno o l'ora sono stati spostati."""
    from core import db

    conn = db.get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT data_appuntamento, ora_appuntamento FROM appuntamenti WHERE id = %s",
            (int(app_id),),
        )
        riga = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()
    if not riga:
        return False
    return _inizio_appuntamento({
        "data_appuntamento": riga[0],
        "ora_appuntamento": riga[1],
    }) == inizio


def _segna(app_id, chiave):
    from core import db

    try:
        db.segna_promemoria_inviato(app_id)
        _gia_segnati.discard(chiave)
        return True
    except Exception as errore:
        _log(f"Registrazione non riuscita per l'appuntamento {app_id}: {errore}")
        return False


def _invia_lotto(pronti):
    from PySide6.QtCore import QDate

    from appuntamenti.nuovo_appuntamento import (
        _numero_whatsapp,
        apri_lotto_whatsapp,
        chiudi_lotto_whatsapp,
        invia_promemoria_whatsapp,
        testo_promemoria_whatsapp,
    )

    da_fare = []
    for app, inizio in pronti:
        app_id = app.get("id")
        if not _numero_whatsapp(app.get("telefono")):
            if app_id not in _senza_numero:
                _senza_numero.add(app_id)
                cliente = str(app.get("cliente") or "Cliente")
                _log(f"Numero mancante per {cliente} ({inizio:%d/%m %H:%M})")
            continue
        da_fare.append((app, inizio))
    if not da_fare:
        return

    apri_lotto_whatsapp()
    try:
        for app, inizio in da_fare:
            app_id = app.get("id")
            cliente = str(app.get("cliente") or "Cliente")
            operatore = str(app.get("operatore") or "Mario")
            data_q = QDate(inizio.year, inizio.month, inizio.day)
            testo = testo_promemoria_whatsapp(
                cliente,
                inizio.strftime("%H:%M"),
                data_q,
                operatore,
                promemoria=True,
            )
            if not _slot_invariato(app_id, inizio):
                _log(f"Appuntamento di {cliente} spostato: il promemoria userà il nuovo orario")
                continue
            _log(f"Invio a {cliente} per il {inizio:%d/%m alle %H:%M}")
            try:
                riuscito = invia_promemoria_whatsapp(app.get("telefono"), testo)
            except Exception:
                _log(traceback.format_exc())
                riuscito = False
            if not _slot_invariato(app_id, inizio):
                _log(f"Appuntamento di {cliente} spostato durante l'invio: si userà il nuovo orario")
                continue
            if not riuscito:
                if _appena_sbloccato_fino and datetime.now() < _appena_sbloccato_fino:
                    _prossimo_tentativo[_chiave(app_id, inizio)] = datetime.now() + timedelta(seconds=2)
                    _log(f"Invio non riuscito per {cliente}. Nuovo tentativo fra un attimo.")
                else:
                    _prossimo_tentativo[_chiave(app_id, inizio)] = datetime.now() + PAUSA_RIPROVA
                    _log(f"Invio non riuscito per {cliente}. Nuovo tentativo tra 10 minuti.")
                continue
            if _segna(app_id, _chiave(app_id, inizio)):
                _log(f"Inviato a {cliente}")
            else:
                _gia_segnati.add(_chiave(app_id, inizio))
                _log(f"Inviato a {cliente}, registrazione nel database da ripetere")
    finally:
        chiudi_lotto_whatsapp()


def _sessione_bloccata():
    """Vero se il computer è sulla schermata della password."""
    if os.name == "nt":
        import ctypes

        user32 = ctypes.windll.user32
        user32.OpenInputDesktop.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_uint]
        user32.OpenInputDesktop.restype = ctypes.c_void_p
        user32.CloseDesktop.argtypes = [ctypes.c_void_p]
        user32.CloseDesktop.restype = ctypes.c_bool
        desktop = user32.OpenInputDesktop(0, False, 0x0100)
        if not desktop:
            return True
        user32.CloseDesktop(desktop)
        return False
    if sys.platform == "darwin":
        from appuntamenti.nuovo_appuntamento import _osascript

        nome = (_osascript(
            'tell application "System Events" to get name of first process whose frontmost is true',
            timeout=3,
        ) or "").strip().lower()
        return nome in {"loginwindow", "securityagent"}
    return False


_schermo_bloccato_log = False
_era_bloccato = False
_appena_sbloccato_fino = None


def _controlla():
    global _invio_in_corso, _primo_controllo, _schermo_bloccato_log
    if _invio_in_corso:
        return

    from core import db

    try:
        elenco = db.get_all_appuntamenti()
    except Exception as errore:
        _log_db(f"Database non raggiungibile: {errore}")
        return

    adesso = datetime.now()
    pronti = []
    for app in elenco or []:
        app_id = app.get("id")
        inizio = _inizio_appuntamento(app)
        chiave = _chiave(app_id, inizio)
        if chiave in _gia_segnati:
            _segna(app_id, chiave)
            continue
        if _gia_inviato(app):
            continue
        prossimo = _prossimo_tentativo.get(chiave)
        if prossimo is not None and adesso < prossimo:
            continue
        base = _base_promemoria(app)
        if inizio is not None and momento_invio(inizio, base) is None:
            cliente = str(app.get("cliente") or "Cliente")
            _log(f"Meno di 24 ore per {cliente}: resta solo la conferma")
            _segna(app_id, chiave)
            continue
        if not va_inviato(inizio, adesso, base):
            continue
        pronti.append((app, inizio))

    if _primo_controllo:
        _primo_controllo = False
        if pronti:
            _log(f"Promemoria da inviare: {len(pronti)}")
        else:
            _log("Nessun promemoria da inviare adesso")
    elif pronti:
        _log(f"Promemoria da inviare: {len(pronti)}")
    if not pronti:
        return
    if _sessione_bloccata():
        if not _schermo_bloccato_log:
            _log("Schermo bloccato: i promemoria partono quando entri")
            _schermo_bloccato_log = True
        return
    if _schermo_bloccato_log:
        _log("Schermo sbloccato: controllo i promemoria")
        _schermo_bloccato_log = False

    _invio_in_corso = True
    try:
        _invia_lotto(pronti)
    except Exception:
        _log(traceback.format_exc())
    finally:
        _invio_in_corso = False


def _guarda_sblocco():
    """Appena togli la password, manda i promemoria rimasti in attesa."""
    global _era_bloccato, _schermo_bloccato_log, _appena_sbloccato_fino
    if _invio_in_corso:
        return
    try:
        bloccato = _sessione_bloccata()
    except Exception:
        return
    if bloccato:
        _era_bloccato = True
        return
    adesso = datetime.now()
    if _era_bloccato:
        _era_bloccato = False
        _schermo_bloccato_log = True
        _appena_sbloccato_fino = adesso + timedelta(seconds=45)
        _prossimo_tentativo.clear()
        _controlla()
        return
    if not _appena_sbloccato_fino or adesso >= _appena_sbloccato_fino:
        return
    if any(quando <= adesso for quando in _prossimo_tentativo.values()):
        _controlla()


def _nascondi_dock_mac():
    """Niente icona nel Dock: come su Windows, il promemoria non ha una finestra."""
    if sys.platform != "darwin":
        return
    try:
        import ctypes

        lib = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        lib.objc_getClass.restype = ctypes.c_void_p
        lib.objc_getClass.argtypes = [ctypes.c_char_p]
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        invia = lib.objc_msgSend
        invia.restype = ctypes.c_void_p
        invia.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        applicazione = invia(
            lib.objc_getClass(b"NSApplication"),
            lib.sel_registerName(b"sharedApplication"),
        )
        invia.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        invia(applicazione, lib.sel_registerName(b"setActivationPolicy:"), 1)
    except Exception as errore:
        _log(f"Icona del Dock non nascosta: {errore}")


def esegui():
    """Controlla gli appuntamenti e manda i promemoria quando è il momento."""
    if not _acquisisci_istanza():
        return 0
    if sys.platform != "win32":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    if sys.platform == "darwin":
        os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
    _prepara_cartella_lavoro()
    _log("Promemoria automatico avviato")

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setQuitOnLastWindowClosed(False)
    _nascondi_dock_mac()
    timer = QTimer()
    timer.timeout.connect(_controlla)
    timer.start(ATTESA_CICLO_MS)
    sblocco = QTimer()
    sblocco.timeout.connect(_guarda_sblocco)
    sblocco.start(400 if os.name == "nt" else 1000)
    QTimer.singleShot(PRIMO_CONTROLLO_MS, _controlla)
    app._promemoria_timer = timer
    app._promemoria_sblocco = sblocco
    return app.exec()
