# promemoria_automatico.py
"""Promemoria WhatsApp che parte da solo, anche con la finestra del programma chiusa.

Il messaggio esce 24 ore prima dell'appuntamento.
Se è stato inserito quando mancava meno di 24 ore, resta solo la conferma.
Se il computer era spento, parte appena si riaccende, purché l'appuntamento non sia già iniziato.
"""
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta

NOME_MUTEX = "Local\\Promemoria105MarioAmmirati"
ETICHETTA_AVVIO_MAC = "it.diecipunto5.agenda.promemoria"
ATTESA_CICLO_MS = 30_000
PRIMO_CONTROLLO_MS = 5_000
PAUSA_RIPROVA = timedelta(minutes=10)

_mutex = None
_blocco_istanza = None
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
    if sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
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

    if sys.platform == "darwin":
        script = os.path.join(_cartella_progetto(), "main.py")
        return [sys.executable, script, "--promemoria-automatico"], _cartella_progetto()

    interprete = sys.executable
    pythonw = os.path.join(os.path.dirname(interprete), "pythonw.exe")
    if os.path.isfile(pythonw):
        interprete = pythonw
    script = os.path.join(_cartella_progetto(), "main.py")
    return [interprete, script, "--promemoria-automatico"], _cartella_progetto()


def _acquisisci_istanza():
    """Una sola copia del servizio. La seconda si chiude subito."""
    global _mutex, _blocco_istanza
    if sys.platform == "darwin":
        import fcntl

        percorso = os.path.join(_cartella_dati(), "promemoria.lock")
        blocco = open(percorso, "a+", encoding="utf-8")
        try:
            fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            blocco.close()
            return False
        blocco.seek(0)
        blocco.truncate()
        blocco.write(str(os.getpid()))
        blocco.flush()
        _blocco_istanza = blocco
        return True

    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.GetLastError.restype = ctypes.c_ulong
    kernel32.SetLastError(0)
    _mutex = kernel32.CreateMutexW(None, False, NOME_MUTEX)
    return bool(_mutex) and kernel32.GetLastError() != 183


def _gia_in_esecuzione():
    if sys.platform == "darwin":
        import fcntl

        percorso = os.path.join(_cartella_dati(), "promemoria.lock")
        if not os.path.isfile(percorso):
            return False
        with open(percorso, "a+", encoding="utf-8") as blocco:
            try:
                fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(blocco, fcntl.LOCK_UN)
        return False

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


def _registra_avvio_mac(comando, cartella):
    """LaunchAgent: il servizio parte all'accesso anche con l'agenda chiusa."""
    import plistlib

    percorso_app = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False) and (
        "/AppTranslocation/" in percorso_app or percorso_app.startswith("/Volumes/")
    ):
        _log("Installa l'agenda in Applicazioni: da qui il promemoria non può partire all'accesso.")
        return

    agenti = os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents")
    os.makedirs(agenti, exist_ok=True)
    percorso = os.path.join(agenti, f"{ETICHETTA_AVVIO_MAC}.plist")
    contenuto = {
        "Label": ETICHETTA_AVVIO_MAC,
        "ProgramArguments": comando,
        "WorkingDirectory": cartella,
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 30,
        "LimitLoadToSessionType": "Aqua",
        "ProcessType": "Background",
    }
    dati = plistlib.dumps(contenuto)
    cambiato = True
    if os.path.isfile(percorso):
        try:
            with open(percorso, "rb") as handle:
                cambiato = handle.read() != dati
        except OSError:
            cambiato = True
    if cambiato:
        with open(percorso, "wb") as handle:
            handle.write(dati)

    dominio = f"gui/{os.getuid()}"
    servizio = f"{dominio}/{ETICHETTA_AVVIO_MAC}"

    def launchctl(*argomenti):
        return subprocess.run(
            ["/bin/launchctl", *argomenti],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            check=False,
        )

    caricato = launchctl("print", servizio).returncode == 0
    if caricato and not cambiato:
        return
    if caricato:
        launchctl("bootout", servizio)
    if launchctl("bootstrap", dominio, percorso).returncode != 0:
        # Mac più vecchi: il comando classico fa la stessa cosa.
        if launchctl("load", "-w", percorso).returncode != 0:
            raise RuntimeError("LaunchAgent del promemoria non caricato")


def _registra_avvio():
    comando, cartella = _comando()
    if sys.platform == "darwin":
        _registra_avvio_mac(comando, cartella)
        return
    _registra_avvio_windows(comando, cartella)


def _avvia_processo():
    comando, cartella = _comando()
    if sys.platform == "darwin":
        subprocess.Popen(
            comando,
            cwd=cartella,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
        return
    kwargs = dict(
        args=comando,
        cwd=cartella,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    staccato = 0x00000008 | 0x00000200
    try:
        subprocess.Popen(creationflags=staccato | 0x01000000, **kwargs)
    except OSError:
        subprocess.Popen(creationflags=staccato, **kwargs)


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


def _accoda_pronti(pronti):
    """Mette in coda i promemoria arrivati. Non li invia: ci pensa la coda dei messaggi."""
    from PySide6.QtCore import QDate

    from appuntamenti.invio_whatsapp import _numero_whatsapp
    from appuntamenti.nuovo_appuntamento import testo_promemoria_whatsapp
    from core import db

    for app, inizio in pronti:
        app_id = app.get("id")
        if not _numero_whatsapp(app.get("telefono")):
            if app_id not in _senza_numero:
                _senza_numero.add(app_id)
                cliente = str(app.get("cliente") or "Cliente")
                _log(f"Numero mancante per {cliente} ({inizio:%d/%m %H:%M})")
            continue
        if not _slot_invariato(app_id, inizio):
            continue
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
        if db.accoda_promemoria_whatsapp(app_id, app.get("telefono"), testo):
            _log(f"Promemoria di {cliente} salvato in coda per il {inizio:%d/%m alle %H:%M}")


def _invia_coda_promemoria():
    """Manda i promemoria in attesa con la stessa coda di aggiungi, modifica ed elimina."""
    from appuntamenti.coda_whatsapp import invia_messaggi_in_coda

    try:
        invia_messaggi_in_coda()
    except Exception:
        _log(traceback.format_exc())


def _sessione_bloccata():
    """Vero se il computer è sulla schermata della password."""
    if sys.platform == "darwin":
        try:
            from Quartz import CGSessionCopyCurrentDictionary
        except Exception:
            # Senza Quartz si tenta comunque: un errore riporta il messaggio in coda.
            return False
        try:
            sessione = CGSessionCopyCurrentDictionary()
        except Exception:
            return False
        if not sessione:
            return True
        return bool(sessione.get("CGSSessionScreenIsLocked", False))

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


_schermo_bloccato_log = False
_era_bloccato = False
_appena_sbloccato_fino = None


def _promemoria_da_mandare():
    """Vero se in coda c'è un promemoria salvato e non ancora inviato."""
    from core import db

    try:
        return db.promemoria_in_coda()
    except Exception:
        return False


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
    if not pronti and not _promemoria_da_mandare():
        return
    if _sessione_bloccata():
        if pronti:
            _accoda_pronti(pronti)
        if not _schermo_bloccato_log:
            _log("Schermo bloccato: i promemoria restano in coda e partono quando entri")
            _schermo_bloccato_log = True
        return
    if _schermo_bloccato_log:
        _log("Schermo sbloccato: controllo i promemoria")
        _schermo_bloccato_log = False

    _invio_in_corso = True
    try:
        if pronti:
            _accoda_pronti(pronti)
        _invia_coda_promemoria()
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


def _nascondi_icona_dock_mac():
    """Il servizio non deve comparire nel Dock come una seconda agenda."""
    if sys.platform != "darwin":
        return
    try:
        from AppKit import NSApplication, NSApplicationActivationPolicyAccessory

        NSApplication.sharedApplication().setActivationPolicy_(
            NSApplicationActivationPolicyAccessory
        )
    except Exception:
        pass


def esegui():
    """Controlla gli appuntamenti e manda i promemoria quando è il momento."""
    if not _acquisisci_istanza():
        return 0
    _prepara_cartella_lavoro()
    _log("Promemoria automatico avviato")

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setQuitOnLastWindowClosed(False)
    _nascondi_icona_dock_mac()
    timer = QTimer()
    timer.timeout.connect(_controlla)
    timer.start(ATTESA_CICLO_MS)
    sblocco = QTimer()
    sblocco.timeout.connect(_guarda_sblocco)
    sblocco.start(400)
    QTimer.singleShot(PRIMO_CONTROLLO_MS, _controlla)
    app._promemoria_timer = timer
    app._promemoria_sblocco = sblocco
    return app.exec()
