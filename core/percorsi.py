import os
import sys


def radice():
    """Cartella dell'app: il progetto in sviluppo, il bundle quando è impacchettata."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def risorsa(*parti):
    return os.path.join(radice(), *parti)
