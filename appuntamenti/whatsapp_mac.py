"""Invio tramite l'app WhatsApp installata su macOS."""

import logging
import subprocess
from pathlib import Path
from urllib.parse import urlencode, quote


_BUNDLE_WHATSAPP = "net.whatsapp.WhatsApp"
_LOG = logging.getLogger(__name__)


class InvioMacIncerto(RuntimeError):
    """Il comando di invio può essere partito senza conferma."""


_permessi_mac_pronti = False


def _verifica_permessi_mac():
    """Controlla Automazione e Accessibilità prima di aprire WhatsApp.

    Senza permessi l'invio non può funzionare: meglio dirlo subito, senza
    lasciare una chat aperta e una bozza a metà.
    """
    global _permessi_mac_pronti
    if _permessi_mac_pronti:
        return
    try:
        automazione = subprocess.run(
            ["/usr/bin/osascript", "-e", 'tell application "System Events" to get name of first process'],
            capture_output=True, encoding="utf-8", timeout=60,
        )
    except subprocess.TimeoutExpired as errore:
        raise RuntimeError(
            "macOS non ha risposto alla richiesta di Automazione. "
            "Controlla Privacy e sicurezza > Automazione e riprova."
        ) from errore
    if automazione.returncode:
        if "-1743" in (automazione.stderr or ""):
            raise RuntimeError(
                "In Privacy e sicurezza > Automazione, consenti all'agenda di controllare System Events."
            )
        raise RuntimeError(
            "macOS non ha eseguito il controllo dei permessi. "
            + (automazione.stderr or "").strip()
        )
    try:
        accessibilita = subprocess.run(
            [
                "/usr/bin/osascript", "-e",
                'tell application "System Events" to tell process "Finder" to get count of windows',
            ],
            capture_output=True, encoding="utf-8", timeout=30,
        )
    except subprocess.TimeoutExpired as errore:
        raise RuntimeError(
            "macOS non ha risposto alla richiesta di Accessibilità. "
            "Controlla Privacy e sicurezza > Accessibilità e riprova."
        ) from errore
    if accessibilita.returncode:
        dettaglio = accessibilita.stderr or ""
        if "-1719" in dettaglio or "-25211" in dettaglio:
            raise RuntimeError("In Privacy e sicurezza > Accessibilità, abilita l'agenda e riaprila.")
        raise RuntimeError("macOS non ha eseguito il controllo dell'Accessibilità. " + dettaglio.strip())
    _permessi_mac_pronti = True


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
    set finestraRaggiunta to false
    tell application id "net.whatsapp.WhatsApp" to activate
    tell application "System Events"
        repeat 16 times
            if exists (first application process whose bundle identifier is "net.whatsapp.WhatsApp") then
                set whatsapp to first application process whose bundle identifier is "net.whatsapp.WhatsApp"
                tell whatsapp
                    set frontmost to true
                    if (count of windows) > 0 then
                        set finestraRaggiunta to true
                        exit repeat
                    end if
                end tell
            end if
            delay 0.25
        end repeat
        if not finestraRaggiunta then return "whatsapp_non_in_primo_piano"

        set campo to my trovaBozza(window 1 of whatsapp, messaggio, false)
        if campo is missing value then set campo to my trovaBozza(window 1 of whatsapp, messaggio, true)
        my mettiCursoreNellaCasella(window 1 of whatsapp, campo)

        set pulsante to my trovaInvio(window 1 of whatsapp)
        if pulsante is not missing value then
            try
                perform action "AXPress" of pulsante
            on error number codice
                if codice is in {-1743, -1719, -25211} then error number codice
            end try
        end if
        if campo is not missing value and my attendeUscita(campo, 4) then return "inviato"

        -- Il messaggio è già nella casella: Invio parte sempre, anche se il testo letto non coincide.
        tell application id "net.whatsapp.WhatsApp" to activate
        tell whatsapp to set frontmost to true
        delay 0.15
        key code 36
        if campo is missing value then
            delay 0.4
            return "inviato"
        end if
        if my attendeUscita(campo, 5) then return "inviato"

        my cliccaPuntoInvio(window 1 of whatsapp)
        if my attendeUscita(campo, 5) then return "inviato"
        key code 36
        if my attendeUscita(campo, 5) then return "inviato"
    end tell
    return "incerto"
end run

on mettiCursoreNellaCasella(finestra, campo)
    tell application "System Events"
        try
            if campo is not missing value then
                set value of attribute "AXFocused" of campo to true
                if value of attribute "AXFocused" of campo then return true
            end if
        end try
        try
            set posizioneFinestra to position of finestra
            set misuraFinestra to size of finestra
            set px to item 1 of posizioneFinestra
            set py to item 2 of posizioneFinestra
            set lw to item 1 of misuraFinestra
            set lh to item 2 of misuraFinestra
            if lw < 200 or lh < 200 then return false
            click at {px + (lw * 0.45), py + lh - 52}
            return true
        on error
            return false
        end try
    end tell
end mettiCursoreNellaCasella

on attendeUscita(campo, tentativi)
    repeat tentativi times
        delay 0.2
        if my casellaVuota(campo) then return true
    end repeat
    return my casellaVuota(campo)
end attendeUscita

on casellaVuota(campo)
    try
        tell application "System Events"
            return (value of campo as text) is ""
        end tell
    on error
        return false
    end try
end casellaVuota

on trovaBozza(finestra, messaggio, profonda)
    tell application "System Events"
        set risultato to missing value
        set elementi to {}
        try
            set elementi to text areas of finestra
        end try
        try
            set elementi to elementi & text fields of finestra
        end try
        if profonda then
            try
                set elementi to entire contents of finestra
            end try
        end if
        repeat with riferimento in elementi
            set elemento to my elementoDi(riferimento)
            if my testoUguale(elemento, messaggio) then
                if risultato is not missing value then return missing value
                set risultato to elemento
            end if
        end repeat
        return risultato
    end tell
end trovaBozza

on trovaInvio(finestra)
    tell application "System Events"
        set migliore to missing value
        set migliorPunteggio to 0
        set fx to 0
        set fy to 0
        set fw to 0
        set fh to 0
        try
            set posizioneFinestra to position of finestra
            set misuraFinestra to size of finestra
            set fx to item 1 of posizioneFinestra
            set fy to item 2 of posizioneFinestra
            set fw to item 1 of misuraFinestra
            set fh to item 2 of misuraFinestra
        end try
        set elementi to {}
        try
            set elementi to entire contents of finestra
        end try
        repeat with riferimento in elementi
            try
                set elementoUI to my elementoDi(riferimento)
                if role of elementoUI is "AXButton" and enabled of elementoUI then
                    if exists action "AXPress" of elementoUI then
                        set punteggio to 0
                        if my etichettaInvio(elementoUI) then set punteggio to punteggio + 100000
                        try
                            set p to position of elementoUI
                            set bx to item 1 of p
                            set by to item 2 of p
                            if fw > 0 and by > fy + (fh * 0.7) and bx > fx + (fw * 0.65) then
                                set punteggio to punteggio + bx
                            end if
                        end try
                        if punteggio > migliorPunteggio then
                            set migliorPunteggio to punteggio
                            set migliore to elementoUI
                        end if
                    end if
                end if
            end try
        end repeat
        return migliore
    end tell
end trovaInvio

on cliccaPuntoInvio(finestra)
    tell application "System Events"
        try
            set posizioneFinestra to position of finestra
            set misuraFinestra to size of finestra
            set px to item 1 of posizioneFinestra
            set py to item 2 of posizioneFinestra
            set lw to item 1 of misuraFinestra
            set lh to item 2 of misuraFinestra
            if lw < 200 or lh < 200 then return false
            click at {px + lw - 46, py + lh - 52}
            return true
        on error
            return false
        end try
    end tell
end cliccaPuntoInvio

on elementoDi(riferimento)
    try
        return contents of riferimento
    on error
        return riferimento
    end try
end elementoDi

on etichettaInvio(pulsante)
    set nomiInvio to {"Invia", "Invia messaggio", "Invia il messaggio", "Send", "Send message"}
    tell application "System Events"
        repeat with nomeAttributo in {"AXTitle", "AXDescription", "AXHelp", "AXValue"}
            try
                if (value of attribute (contents of nomeAttributo) of pulsante as text) is in nomiInvio then return true
            end try
        end repeat
    end tell
    return false
end etichettaInvio

on testoUguale(campo, messaggio)
    try
        tell application "System Events"
            set ruolo to role of campo
            if ruolo is not in {"AXTextArea", "AXTextField"} then return false
            set bozza to value of campo as text
        end tell
        considering case
            return bozza is messaggio
        end considering
    on error
        return false
    end try
end testoUguale
'''


def invia(numero, testo, progresso=None, *, aperto):
    """Apre WhatsApp, scrive il messaggio nella chat e lo invia."""
    _verifica_permessi_mac()
    url = "whatsapp://send?" + urlencode({"phone": numero, "text": testo}, quote_via=quote)
    try:
        apertura = subprocess.run(
            ["/usr/bin/open", "-b", _BUNDLE_WHATSAPP, url],
            capture_output=True, encoding="utf-8", errors="replace", timeout=10,
        )
    except subprocess.TimeoutExpired as errore:
        raise RuntimeError("macOS non ha aperto WhatsApp Desktop entro il tempo previsto.") from errore
    if apertura.returncode:
        raise RuntimeError("Installa e apri WhatsApp Desktop sul Mac, quindi collega il telefono nell'app.")
    aperto()
    if progresso:
        progresso(0.45)
    try:
        esito = subprocess.run(
            ["/usr/bin/osascript", "-", testo],
            input=_INVIA, capture_output=True, encoding="utf-8", timeout=45,
        )
    except subprocess.TimeoutExpired as errore:
        raise InvioMacIncerto("Controlla nella chat se il messaggio è partito.") from errore
    stato = esito.stdout.strip()
    if esito.returncode:
        if "-1743" in esito.stderr:
            raise RuntimeError("In Privacy e sicurezza > Automazione, consenti all'agenda di controllare System Events.")
        if "-1719" in esito.stderr or "-25211" in esito.stderr:
            stato = "accessibilita_negata"
        else:
            raise InvioMacIncerto(
                "Lo script di WhatsApp si è interrotto. Controlla la chat prima di riprovare. "
                + esito.stderr.strip()
            )
    if stato == "accessibilita_negata":
        raise RuntimeError("In Privacy e sicurezza > Accessibilità, abilita l'agenda e riaprila.")
    if stato == "whatsapp_non_in_primo_piano":
        raise RuntimeError("WhatsApp Desktop non era in primo piano con una finestra aperta durante l'invio.")
    if stato == "bozza_non_verificata":
        raise RuntimeError("La casella di WhatsApp Desktop non ha restituito il testo atteso. Verifica la bozza nella chat.")
    if stato != "inviato":
        raise InvioMacIncerto("WhatsApp non ha confermato l'invio. Controlla la chat.")
    if progresso:
        progresso(0.98)
    return True


def chiudi():
    """Chiude WhatsApp senza cambiare la sessione collegata."""
    from AppKit import NSRunningApplication

    for whatsapp in NSRunningApplication.runningApplicationsWithBundleIdentifier_(_BUNDLE_WHATSAPP):
        if not whatsapp.isTerminated() and not whatsapp.terminate():
            _LOG.warning("macOS non ha accettato la richiesta di chiusura di WhatsApp Desktop.")
