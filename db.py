from datetime import date, timedelta
import os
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
    """Verifica direttamente nel DB se esiste già un appuntamento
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

def add_appuntamento(cliente, telefono, data, ora, note, operatore="Mario"):
    """Inserisce un nuovo appuntamento prevenendo i duplicati."""
    if is_orario_occupato(data, ora, operatore):
        raise ValueError(f"L'orario {ora} per {operatore} in data {data} è già occupato!")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            INSERT INTO appuntamenti (cliente, telefono, data_appuntamento, ora_appuntamento, note, operatore) 
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (cliente, telefono, data, ora, note, operatore))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

def update_appuntamento(app_id, cliente, telefono, data, ora, note, operatore="Mario", totale=0.0):
    """Aggiorna un appuntamento esistente nel database MySQL salvando il prezzo totale."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            UPDATE appuntamenti 
            SET cliente = %s, 
                telefono = %s, 
                data_appuntamento = %s, 
                ora_appuntamento = %s, 
                note = %s,
                operatore = %s,
                prezzi = %s
            WHERE id = %s
        """
        cursor.execute(
            query, (cliente, telefono, data, ora, note, operatore, float(totale), int(app_id))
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

def get_tutti_pazienti(operatore=None):
    """Recupera l'elenco dei clienti per l'autocompletamento, eventualmente filtrati per operatore."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if operatore:
            query = "SELECT DISTINCT cliente FROM appuntamenti WHERE cliente IS NOT NULL AND cliente != '' AND LOWER(operatore) = LOWER(%s)"
            cursor.execute(query, (operatore,))
        else:
            query = "SELECT DISTINCT cliente FROM appuntamenti WHERE cliente IS NOT NULL AND cliente != ''"
            cursor.execute(query)
            
        clienti = [row[0] for row in cursor.fetchall() if row[0]]
        return clienti
    finally:
        cursor.close()
        conn.close()

def get_telefono_by_cliente(cliente_nome):
    """Cerca e restituisce l'ultimo numero di telefono per un cliente usando una ricerca parziale."""
    if not cliente_nome:
        return ""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Usiamo LIKE con i wildcard '%' per trovare il cliente anche se digiti solo il nome
        query = "SELECT telefono FROM appuntamenti WHERE cliente LIKE %s ORDER BY id DESC LIMIT 1"
        cursor.execute(query, (f"%{cliente_nome.strip()}%",))
        res = cursor.fetchone()
        if res and res[0] is not None:
            return str(res[0]).strip()
        return ""
    finally:
        cursor.close()
        conn.close()

def get_ultimo_operatore_by_cliente(cliente_nome):
    """Restituisce l'operatore dell'ultimo appuntamento associato al cliente (ricerca parziale)."""
    if not cliente_nome:
        return None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        query = "SELECT operatore FROM appuntamenti WHERE cliente LIKE %s ORDER BY data_appuntamento DESC, ora_appuntamento DESC LIMIT 1"
        cursor.execute(query, (f"%{cliente_nome.strip()}%",))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result and result[0]:
            return str(result[0]).strip()
    except Exception as e:
        print(f"Errore in get_ultimo_operatore_by_cliente: {e}")
    return None

def aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo):
    """Aggiorna il prezzo gestendo eventuali stringhe con simboli di valuta."""
    if isinstance(nuovo_prezzo, str):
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