"""Prova, su Windows, il clic che deve premere Invia.

Non apre una chat e non manda messaggi. Controlla tre cose:
- il clic sul pulsante verde torna al punto chiesto e rimette il mouse dov'era;
- un punto fuori schermo non genera clic;
- il confronto della bozza non scambia un messaggio con un altro.

Se WhatsApp Desktop è già aperto, legge solo i nomi dei pulsanti. Non clicca.
"""
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))

import appuntamenti.invio_whatsapp as invio


class MouseFinto:
    def __init__(self):
        self.x = 120
        self.y = 80
        self.chiamate = []
        self.blocco_ai_clic = []

    def GetCursorPos(self, riferimento):
        riferimento._obj.x = self.x
        riferimento._obj.y = self.y
        return 1

    def SetCursorPos(self, x, y):
        self.x = int(x)
        self.y = int(y)
        self.chiamate.append(("pos", self.x, self.y))
        return 1

    def mouse_event(self, flags, dx, dy, data, extra):
        self.chiamate.append(("mouse", int(flags), self.x, self.y))
        self.blocco_ai_clic.append(invio._blocco_nascondi)
        return None

    def GetSystemMetrics(self, indice):
        return {76: 0, 77: 0, 78: 1920, 79: 1080}.get(int(indice), 0)


def _installa_mouse():
    mouse = MouseFinto()

    def user32():
        return mouse

    user32.metriche_pronte = True
    precedente = invio._user32
    invio._user32 = user32
    return mouse, precedente


def prova_clic_sul_punto():
    mouse, precedente = _installa_mouse()
    try:
        invio._blocco_nascondi = False
        invio._clicca_breve(640, 400)
        if invio._blocco_nascondi:
            raise SystemExit("Dopo il clic il blocco della finestra resta attivo.")
    finally:
        invio._user32 = precedente
        invio._blocco_nascondi = False
    atteso = [
        ("pos", 640, 400),
        ("mouse", 0x0002, 640, 400),
        ("mouse", 0x0004, 640, 400),
        ("pos", 120, 80),
    ]
    if mouse.chiamate != atteso:
        raise SystemExit(f"Il clic non torna sul pulsante e non rimette il mouse: {mouse.chiamate}")
    if mouse.blocco_ai_clic != [True, True]:
        raise SystemExit(f"Durante il clic la finestra può spostarsi: {mouse.blocco_ai_clic}")
    print("clic sul punto: ok")


def prova_clic_fuori_schermo():
    mouse, precedente = _installa_mouse()
    try:
        invio._clicca_breve(-50, 10)
    finally:
        invio._user32 = precedente
    if any(voce[0] == "mouse" for voce in mouse.chiamate):
        raise SystemExit(f"Ha cliccato fuori schermo: {mouse.chiamate}")
    if (mouse.x, mouse.y) != (120, 80):
        raise SystemExit(f"Fuori schermo ha spostato il mouse: {mouse.x}, {mouse.y}")
    print("clic fuori schermo: ok")


def prova_bozza():
    messaggio = "Buongiorno Anna,\nLe confermiamo il Suo appuntamento."
    if not invio._bozza_contiene_messaggio("BOZZA:" + messaggio, messaggio):
        raise SystemExit("Non riconosce la bozza giusta.")
    if invio._bozza_contiene_messaggio("BOZZA:" + messaggio + " altro", messaggio):
        raise SystemExit("Scambia la bozza con un testo più lungo.")
    if invio._bozza_contiene_messaggio("VUOTA", messaggio):
        raise SystemExit("Tratta la casella vuota come un messaggio pronto.")
    unito = "BOZZA:Buongiorno Anna, Le confermiamo il Suo appuntamento."
    if not invio._bozza_contiene_messaggio(unito, messaggio):
        raise SystemExit("Non riconosce la stessa bozza se WhatsApp unisce le righe.")
    con_orologio = "BOZZA:Ora: 11:00"
    if not invio._bozza_contiene_messaggio(con_orologio, "🕐 Ora: 11:00"):
        raise SystemExit("Rifiuta la bozza solo perché manca l'emoji dell'ora.")
    print("bozza: ok")


def prova_whatsapp_aperto():
    """Legge i pulsanti già visibili. Non sposta il mouse e non invia."""
    finestre = invio._finestre_ui_whatsapp()
    if not finestre:
        print("whatsapp: non aperto, nessun clic")
        return

    def calcolo(auto, uia):
        cond = auto.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId,
            getattr(uia, "UIA_ButtonControlTypeId", 50000),
        )
        nomi = []
        for hwnd in finestre:
            try:
                finestra = auto.ElementFromHandle(int(hwnd))
                lista = finestra.FindAll(uia.TreeScope_Descendants, cond)
            except Exception as errore:
                return f"lettura non riuscita: {errore}"
            for indice in range(int(lista.Length)):
                try:
                    nome = str(lista.GetElement(indice).CurrentName or "").strip()
                except Exception:
                    continue
                if nome and nome not in nomi:
                    nomi.append(nome)
        casella = invio._trova_casella_messaggio(auto, uia)
        lunghezza = 0
        if casella is not None:
            lunghezza = len(invio._valore_elemento(casella, uia) or "")
        return nomi, lunghezza

    esito = invio._sul_filo_automazione(calcolo)
    if not isinstance(esito, tuple):
        print(f"whatsapp aperto, {esito}")
        return
    nomi, lunghezza = esito
    invio_trovato = [
        nome for nome in nomi
        if "invia" in nome.lower() or nome.lower() in {"send", "send message"}
    ]
    print(f"whatsapp aperto: casella con {lunghezza} caratteri")
    print(f"pulsante Invia: {invio_trovato or 'non trovato'}")
    if nomi:
        print("pulsanti letti: " + ", ".join(nomi[:12]))


def main():
    if sys.platform != "win32":
        raise SystemExit("Questa prova gira solo su Windows.")
    prova_bozza()
    prova_clic_sul_punto()
    prova_clic_fuori_schermo()
    prova_whatsapp_aperto()
    print("ESITO: prove Windows superate")


if __name__ == "__main__":
    main()
