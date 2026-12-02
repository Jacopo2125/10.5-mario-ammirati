"""Prova, su un Mac vero, il clic che deve premere Invia.

Non apre WhatsApp e non manda messaggi. Controlla tre cose:
- lo script del clic è AppleScript valido;
- il punto calcolato sta sul pulsante, dentro la finestra;
- l'evento mouse costruito da Python, sul chip Apple, conserva il punto.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
SORGENTE = RADICE / "appuntamenti" / "nuovo_appuntamento.py"


def estrai(nome):
    testo = SORGENTE.read_text(encoding="utf-8")
    inizio = testo.index(f"def {nome}")
    fine = testo.index("\ndef ", inizio + 1)
    return testo[inizio:fine]


def script_tra_virgolette(corpo):
    trovati = re.findall(r'"""(.*?)"""', corpo, re.S)
    for pezzo in trovati:
        if "tell application" in pezzo:
            return pezzo
    raise SystemExit(f"Script non trovato in {corpo[:40]!r}")


def compila(nome, script):
    percorso = Path(tempfile.gettempdir()) / f"{nome}.applescript"
    percorso.write_text(script, encoding="utf-8")
    risultato = subprocess.run(
        ["osacompile", "-o", str(percorso.with_suffix(".scpt")), str(percorso)],
        capture_output=True,
        text=True,
    )
    if risultato.returncode != 0:
        print(risultato.stderr.strip())
        raise SystemExit(f"AppleScript non valido: {nome}")
    print(f"compilato: {nome}")


def prova_sorgente():
    invia = estrai("_invia_bozza_con_invio")
    tasto = estrai("_premi_tasto_reale_mac")
    desktop = estrai("_invia_con_whatsapp_desktop")
    if "_invia_con_whatsapp_desktop_mac_corpo" in desktop:
        raise SystemExit("Il Mac non usa l'invio di Windows.")
    if "_premi_tasto_reale_mac(36, fase=\"giu\")" not in invia or "_invia_input_windows" not in invia:
        raise SystemExit("Manca l'invio unico di Windows.")
    if invia.count("_messaggio_uscito(") < 2:
        raise SystemExit("L'invio non controlla che il testo sia uscito.")
    if "_messaggio_uscito_mac(" in invia:
        raise SystemExit("Il Mac non usa lo stesso controllo di Windows.")
    if "_premi_pulsante_verde_mac()" in invia:
        raise SystemExit("L'invio segna il messaggio come partito senza controllare la casella.")
    if "CGEventCreateKeyboardEvent" not in tasto:
        raise SystemExit("Invio non usa il tasto vero di macOS.")
    if "CGEventCreateMouseEvent" in invia:
        raise SystemExit("L'invio usa ancora l'evento mouse di Python.")
    print("sorgente: ok")


def prova_script():
    mostra = script_tra_virgolette(estrai("_blocco_mostra_whatsapp_mac"))
    testo = script_tra_virgolette(estrai("_clicca_nel_testo_mac"))
    testo = testo.replace("__MOSTRA__", mostra)
    if "click at {px + (w * 0.62), py + (h * 0.93)}" not in testo:
        raise SystemExit("Lo script non clicca dentro la casella.")
    compila("casella", testo)


def prova_punto_dentro_finestra():
    """Finestra 1100x800 in (80, 60): stesso punto della casella di Windows."""
    px, py, larghezza, altezza = 80, 60, 1100, 800
    x = px + (larghezza * 0.62)
    y = py + (altezza * 0.93)
    if not (px < x < px + larghezza and py < y < py + altezza):
        raise SystemExit(f"Il clic nella casella esce dalla finestra: {x}, {y}")
    if x > px + larghezza - 80:
        raise SystemExit("Il clic nella casella finisce sul microfono.")
    print(f"punto casella: {x:.0f}, {y:.0f}")


def prova_evento_python():
    """Crea l'evento mouse come faceva il programma e rilegge il punto in C."""
    codice = r"""
#include <CoreGraphics/CoreGraphics.h>
void leggi_punto(CGEventRef evento, double *x, double *y) {
    CGPoint punto = CGEventGetLocation(evento);
    *x = punto.x;
    *y = punto.y;
}
"""
    cartella = Path(tempfile.gettempdir())
    sorgente = cartella / "leggi_punto.c"
    libreria = cartella / "libleggi_punto.dylib"
    sorgente.write_text(codice, encoding="utf-8")
    compilato = subprocess.run(
        [
            "clang", "-dynamiclib", "-framework", "CoreGraphics",
            "-o", str(libreria), str(sorgente),
        ],
        capture_output=True,
        text=True,
    )
    if compilato.returncode != 0:
        print(compilato.stderr.strip())
        raise SystemExit("Non compila la lettura del punto.")

    import ctypes

    class Punto(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

    grafica = ctypes.CDLL(
        "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
    )
    grafica.CGEventCreateMouseEvent.restype = ctypes.c_void_p
    grafica.CGEventCreateMouseEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, Punto, ctypes.c_uint32,
    ]
    grafica.CFRelease.argtypes = [ctypes.c_void_p]
    lettura = ctypes.CDLL(str(libreria))
    lettura.leggi_punto.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
    ]

    evento = grafica.CGEventCreateMouseEvent(None, 5, Punto(320.0, 240.0), 0)
    if not evento:
        raise SystemExit("CoreGraphics non ha creato l'evento mouse.")
    x = ctypes.c_double()
    y = ctypes.c_double()
    lettura.leggi_punto(evento, ctypes.byref(x), ctypes.byref(y))
    grafica.CFRelease(evento)
    print(f"evento python: chiesto 320,240 letto {x.value:.1f},{y.value:.1f}")
    if abs(x.value - 320.0) > 1 or abs(y.value - 240.0) > 1:
        print("ESITO: l'evento mouse di Python non conserva il punto. Il clic sul pulsante manca.")
        return False
    print("ESITO: l'evento mouse di Python conserva il punto.")
    return True


def prova_clic_sistema():
    """Chiede al sistema un clic. Se il Mac lo vieta, lo scrive e non manda nulla."""
    risultato = subprocess.run(
        ["osascript", "-e", 'tell application "System Events" to click at {1, 1}'],
        capture_output=True,
        text=True,
    )
    errore = (risultato.stderr or "").strip()
    if risultato.returncode == 0:
        print("clic di sistema: eseguito")
        return True
    print(f"clic di sistema rifiutato: {errore}")
    return False


def main():
    prova_sorgente()
    prova_punto_dentro_finestra()
    if sys.platform != "darwin":
        print("Il resto della prova (compilazione e clic) gira solo su macOS.")
        return
    prova_script()
    evento_ok = prova_evento_python()
    clic_ok = prova_clic_sistema()
    if not evento_ok:
        print("Il vecchio clic da Python è inaffidabile su questo Mac.")
    if not clic_ok:
        print(
            "Questo Mac di prova non ha il permesso Accessibilità, "
            "quindi non può premere Invia dentro WhatsApp."
        )


if __name__ == "__main__":
    main()
