import os
import sys


def radice():
    """Cartella del programma: il progetto in sviluppo, la cartella interna quando è impacchettato."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def risorsa(*parti):
    return os.path.join(radice(), *parti)
