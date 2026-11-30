"""Sistema su cui gira l'agenda: Windows oppure macOS, vecchio o recente."""
import platform
import sys


def e_windows():
    return sys.platform == "win32"


def e_macos():
    return sys.platform == "darwin"


def versione_macos():
    """Numeri della versione, per esempio (14, 5) o (10, 15, 7). Vuoto se non è un Mac."""
    if not e_macos():
        return ()
    testo = ""
    try:
        testo = platform.mac_ver()[0] or ""
    except Exception:
        testo = ""
    if not testo or testo.startswith("10.16"):
        # Alcune versioni di Python chiamano macOS 11 «10.16».
        try:
            import subprocess

            letto = subprocess.run(
                ["sw_vers", "-productVersion"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            testo = (letto.stdout or "").strip() or testo
        except (OSError, subprocess.TimeoutExpired):
            pass
    numeri = []
    for pezzo in str(testo).split("."):
        if not pezzo.isdigit():
            break
        numeri.append(int(pezzo))
    return tuple(numeri)


def macos_almeno(maggiore, minore=0):
    """Vero se questo Mac è della versione indicata o di una più nuova."""
    versione = versione_macos()
    if len(versione) < 2:
        return False
    return versione >= (maggiore, minore)
