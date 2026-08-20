import os
from datetime import date, timedelta
import mysql.connector
from config import DB_CONFIG


def get_db_connection():
    """Restituisce una connessione attiva a MySQL usando DB_CONFIG o fallback su .env."""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except Exception:
        return mysql.connector.connect(
            host=os.getenv("HOST", "localhost"),
            user=os.getenv("USER", "root"),
            password=os.getenv("PASSWORD_ROOT", ""),
            database=os.getenv("DATABASE", ""),
        )


# Alias per mantenere la compatibilità con chiamate legacy
get_connection = get_db_connection


def get_all_appuntamenti():
    """Recupera tutti gli appuntamenti ordinati per data e ora, formattando i tipi di dato."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM appuntamenti ORDER BY data_appuntamento ASC, ora_appuntamento ASC"
        )
        appuntamenti = cursor.fetchall()

        # Normalizzazione tipi di dato per la GUI (convert/format)
        for app in appuntamenti:
            # Data -> stringa 'YYYY-MM-DD'
            if isinstance(app.get("data_appuntamento"), date):
                app["data_appuntamento"] = app["data_appuntamento"].strftime("%Y-%m-%d")

            # Ora -> stringa 'HH:MM'
            ora = app.get("ora_appuntamento")
            if isinstance(ora, timedelta):
                tot_sec = int(ora.total_seconds())
                ore = tot_sec // 3600
                minuti = (tot_sec % 3600) // 60
                app["ora_appuntamento"] = f"{ore:02d}:{minuti:02d}"
            elif ora is not None:
                app["ora_appuntamento"] = str(ora)[:5]

        return appuntamenti
    finally:
        cursor.close()
        conn.close()


# Alias fondamentale per la GUI
get_appuntamenti = get_all_appuntamenti


def is_orario_occupato(data, ora, operatore="Mario"):
    """
    Verifica direttamente nel DB se esiste già un appuntamento 
    per la stessa data, ora e operatore.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            SELECT COUNT(*) FROM appuntamenti 
            WHERE data_appuntamento = %s 
              AND TIME_FORMAT(ora_appuntamento, '%H:%i') = TIME_FORMAT(%s, '%H:%i')
              AND LOWER(operatore) = LOWER(%s)
        """
        cursor.execute(query, (data, ora, operatore))
        count = cursor.fetchone()[0]
        return count > 0
    finally:
        cursor.close()
        conn.close()


def add_appuntamento(paziente, telefono, data, ora, note, operatore="Mario"):
    """Inserisce un nuovo appuntamento prevenendo i duplicati."""
    if is_orario_occupato(data, ora, operatore):
        raise ValueError(f"L'orario {ora} per {operatore} in data {data} è già occupato!")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            INSERT INTO appuntamenti (paziente, telefono, data_appuntamento, ora_appuntamento, note, operatore) 
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (paziente, telefono, data, ora, note, operatore))
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def update_appuntamento(app_id, paziente, telefono, data, ora, note, operatore="Mario", totale=0.0):
    """Aggiorna un appuntamento esistente nel database MySQL salvando il prezzo totale."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            UPDATE appuntamenti 
            SET paziente = %s, 
                telefono = %s, 
                data_appuntamento = %s, 
                ora_appuntamento = %s, 
                note = %s,
                operatore = %s,
                prezzi = %s
            WHERE id = %s
        """
        cursor.execute(
            query, (paziente, telefono, data, ora, note, operatore, float(totale), int(app_id))
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def delete_appuntamento(app_id):
    """Elimina un appuntamento tramite il suo ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM appuntamenti WHERE id = %s", (app_id,))
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def get_tutti_pazienti():
    """Recupera l'elenco dei clienti per l'autocompletamento."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT DISTINCT paziente FROM appuntamenti WHERE paziente IS NOT NULL AND paziente != ''"
        )
        pazienti = [row[0] for row in cursor.fetchall()]
        return pazienti
    finally:
        cursor.close()
        conn.close()


def get_telefono_by_paziente(paziente_nome):
    """Cerca e restituisce l'ultimo numero di telefono per un cliente."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT telefono FROM appuntamenti WHERE paziente = %s ORDER BY id DESC LIMIT 1",
            (paziente_nome,),
        )
        res = cursor.fetchone()
        return res[0] if res else ""
    finally:
        cursor.close()
        conn.close()
def get_ultimo_operatore_by_paziente(paziente_nome):
    """Restituisce l'operatore dell'ultimo appuntamento associato al paziente."""
    try:
        conn = get_connection() # Assumi la tua connessione attiva
        cursor = conn.cursor()
        # Esempio con query SQL (modificala in base a come è strutturata la tua tabella)
        query = "SELECT operatore FROM appuntamenti WHERE paziente = %s ORDER BY data_appuntamento DESC, ora_appuntamento DESC LIMIT 1"
        cursor.execute(query, (paziente_nome,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if result:
            return result[0] # Ritorna il nome dell'operatore (es. 'Mario' o 'Daniela')
    except Exception as e:
        print(f"Errore in get_ultimo_operatore_by_paziente: {e}")
    return None

def aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo):
    """Aggiorna il prezzo gestendo eventuali stringhe con simboli di valuta."""
    if isinstance(nuovo_prezzo, str):
        # Rimuove '€', spazi e converte la virgola in punto
        nuovo_prezzo = nuovo_prezzo.replace("€", "").replace(",", ".").strip()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = "UPDATE appuntamenti SET prezzi = %s WHERE id = %s"
        cursor.execute(query, (float(nuovo_prezzo), int(app_id)))
        conn.commit()
    finally:
        cursor.close()
        conn.close()