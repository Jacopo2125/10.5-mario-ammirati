"""Invio tramite l'app WhatsApp installata su macOS."""

import subprocess
from pathlib import Path
from urllib.parse import urlencode, quote


class InvioMacIncerto(RuntimeError):
    """Il comando di invio può essere partito senza conferma."""


def blocca_coda():
    """Impedisce a due istanze dell'agenda di usare WhatsApp insieme."""
    import fcntl

    cartella = Path.home() / "Library" / "Application Support" / "10.5 Mario Ammirati"
    cartella.mkdir(parents=True, exist_ok=True)
    blocco = (cartella / "invio_whatsapp.lock").open("a")
    try:
        fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as errore:
        blocco.close()
        raise TimeoutError("Un altro invio WhatsApp è ancora in corso.") from errore
    except OSError:
        blocco.close()
        raise
    return blocco


_INVIA = r'''
on run argv
    set messaggio to item 1 of argv
    set campo to missing value
    tell application "System Events"
        repeat 40 times
            if exists process "WhatsApp" then
                tell process "WhatsApp"
                    if frontmost and (count of windows) > 0 then
                        set campo to missing value
                        try
                            set candidato to value of attribute "AXFocusedUIElement"
                            if my testoUguale(candidato, messaggio) then set campo to candidato
                        end try
                        if campo is not missing value then exit repeat
                    end if
                end tell
            end if
            delay 0.25
        end repeat
        if campo is missing value then return "bozza_non_verificata"
        tell process "WhatsApp"
            if not frontmost then return "bozza_non_verificata"
            set candidato to value of attribute "AXFocusedUIElement"
            if not my testoUguale(candidato, messaggio) then return "bozza_non_verificata"
        end tell
        try
            key code 36
            repeat 20 times
                delay 0.25
                if (value of campo as text) is "" then return "inviato"
            end repeat
        end try
    end tell
    return "incerto"
end run

on testoUguale(campo, messaggio)
    tell application "System Events"
        set ruolo to role of campo
        if ruolo is not in {"AXTextArea", "AXTextField"} then return false
        set bozza to value of campo as text
    end tell
    considering case, diacriticals, expansion, hyphens, punctuation and white space
        return bozza is messaggio
    end considering
end testoUguale
'''


def invia(numero, testo, progresso=None, *, aperto):
    """Apre la chat nell'app e preme Invio solo con la bozza verificata."""
    url = "whatsapp://send?" + urlencode({"phone": numero, "text": testo}, quote_via=quote)
    apertura = subprocess.run(
        ["/usr/bin/open", "-b", "net.whatsapp.WhatsApp", url],
        capture_output=True, timeout=10,
    )
    if apertura.returncode:
        raise RuntimeError("Installa e apri WhatsApp Desktop sul Mac, quindi collega il telefono nell'app.")
    aperto()
    if progresso:
        progresso(0.45)
    try:
        esito = subprocess.run(
            ["/usr/bin/osascript", "-", testo],
            input=_INVIA, capture_output=True, encoding="utf-8", timeout=30,
        )
    except subprocess.TimeoutExpired as errore:
        raise InvioMacIncerto("Controlla nella chat se il messaggio è partito.") from errore
    if esito.returncode:
        raise RuntimeError("Consenti all'agenda di controllare System Events in Automazione e abilitala in Accessibilità.")
    stato = esito.stdout.strip()
    if stato == "bozza_non_verificata":
        raise RuntimeError("Apri WhatsApp Desktop, completa il collegamento e verifica la chat: la bozza non è stata riconosciuta.")
    if stato != "inviato":
        raise InvioMacIncerto("WhatsApp non ha confermato l'invio. Controlla la chat.")
    if progresso:
        progresso(0.98)
    return True


def chiudi():
    """Chiude WhatsApp senza cambiare la sessione collegata."""
    try:
        subprocess.run(
            ["/usr/bin/osascript", "-e",
             'if application id "net.whatsapp.WhatsApp" is running then tell application id "net.whatsapp.WhatsApp" to quit'],
            capture_output=True, timeout=10,
        )
    except subprocess.TimeoutExpired:
        pass
