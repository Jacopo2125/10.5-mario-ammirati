import os
import sys
from dotenv import load_dotenv

from core.percorsi import radice

# Percorso del .env usato davvero, oppure None se non ne è stato trovato nessuno.
ENV_TROVATO = None


def _carica_env():
    """Carica il .env accanto all'app sul Mac, poi quello incluso, poi quello del codice."""
    global ENV_TROVATO
    cartelle = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        cartelle.append(exe_dir)
        if exe_dir.replace("\\", "/").endswith("/Contents/MacOS"):
            app_bundle = os.path.dirname(os.path.dirname(exe_dir))
            cartelle.insert(0, os.path.dirname(app_bundle))
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            cartelle.append(meipass)
    cartelle.append(radice())
    cartelle.append(os.getcwd())
    for cartella in cartelle:
        percorso = os.path.join(cartella, ".env")
        if os.path.isfile(percorso):
            load_dotenv(percorso, override=True)
            ENV_TROVATO = percorso
            return


_carica_env()

DB_HOST = os.getenv('HOST', '127.0.0.1')
DB_USER = os.getenv('USER', 'root')
DB_PASSWORD = os.getenv('PASSWORD_ROOT', '')
DB_NAME = os.getenv('DATABASE', 'db_10.5')

DB_CONFIG = {
    'host': DB_HOST,
    'user': DB_USER,
    'password': DB_PASSWORD,
    'database': DB_NAME,
    'connection_timeout': 5,
}