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
    tell application "System Events"
        repeat 48 times
            if exists (first application process whose bundle identifier is "net.whatsapp.WhatsApp") then
                set whatsapp to first application process whose bundle identifier is "net.whatsapp.WhatsApp"
                tell whatsapp
                    if frontmost and (count of windows) > 0 then
                        set finestraRaggiunta to true
                        set campo to missing value
                        try
                            set candidato to value of attribute "AXFocusedUIElement"
                            if my testoUguale(candidato, messaggio) then set campo to candidato
                        end try
                        if campo is missing value then
                            set campo to my trovaBozza(window 1, messaggio)
                        end if
                        if campo is not missing value then exit repeat
                    end if
                end tell
            end if
            delay 0.25
        end repeat
        if not finestraRaggiunta then return "whatsapp_non_in_primo_piano"
        if campo is missing value then return "bozza_non_verificata"
        tell whatsapp
            if not frontmost then return "bozza_non_verificata"
            if not my testoUguale(campo, messaggio) then return "bozza_non_verificata"
            set pulsante to my trovaInvio(window 1)
            set cursoreVerificato to false
            if pulsante is missing value then
                try
                    if not (value of attribute "AXFocused" of campo) then
                        set value of attribute "AXFocused" of campo to true
                    end if
                    set cursoreVerificato to value of attribute "AXFocused" of campo
                end try
                if not cursoreVerificato then return "invio_non_disponibile"
            end if
        end tell
        if not frontmost of whatsapp then return "bozza_non_verificata"
        if not my testoUguale(campo, messaggio) then return "bozza_non_verificata"
        try
            if pulsante is missing value then
                key code 36
            else
                perform action "AXPress" of pulsante
            end if
        on error number codice
            if codice is in {-1743, -1719, -25211} then error number codice
            return "comando_non_confermato"
        end try
        repeat 20 times
            delay 0.25
            try
                if (value of campo as text) is "" then return "inviato"
            end try
        end repeat
    end tell
    return "incerto"
end run

on trovaBozza(finestra, messaggio)
    tell application "System Events"
        set risultato to missing value
        set elementi to get entire contents of finestra
        repeat with riferimento in elementi
            set elemento to contents of riferimento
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
        set risultato to missing value
        set elementi to get entire contents of finestra
        repeat with elemento in elementi
            try
                set elementoUI to contents of elemento
                if role of elementoUI is "AXButton" and enabled of elementoUI then
                    if (exists action "AXPress" of elementoUI) and my etichettaInvio(elementoUI) then
                        if risultato is not missing value then return missing value
                        set risultato to elementoUI
                    end if
                end if
            end try
        end repeat
        return risultato
    end tell
end trovaInvio

on etichettaInvio(pulsante)
    set nomiInvio to {"Invia", "Invia messaggio", "Invia il messaggio", "Send", "Send message"}
    tell application "System Events"
        repeat with nomeAttributo in {"AXTitle", "AXDescription", "AXHelp"}
            try
                if (value of attribute (contents of nomeAttributo) of pulsante) is in nomiInvio then return true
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
    """Apre la chat nell'app e invia solo con la bozza verificata."""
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
            input=_INVIA, capture_output=True, encoding="utf-8", timeout=30,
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
    if stato == "invio_non_disponibile":
        raise RuntimeError("La bozza è pronta, ma macOS non ha attivato il cursore né trovato il pulsante Invia.")
    if stato == "comando_non_confermato":
        raise InvioMacIncerto("macOS ha restituito un errore durante il comando Invia. Controlla la chat.")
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
