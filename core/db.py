from datetime import date, datetime, timedelta
import json
import os
import threading
import mysql.connector
from core.config import DB_CONFIG
from core.percorsi import radice

_schema_pronto = False
_avvio_db = threading.Event()
_errore_avvio = None


def _connessione_server():
    """Connessione al server, senza scegliere il database: potrebbe non esistere ancora."""
    return mysql.connector.connect(
        host=DB_CONFIG.get("host") or os.getenv("HOST", "localhost"),
        user=DB_CONFIG.get("user") or os.getenv("USER", "root"),
        password=DB_CONFIG.get("password") if DB_CONFIG.get("password") is not None else os.getenv("PASSWORD_ROOT", ""),
        connection_timeout=DB_CONFIG.get("connection_timeout", 5),
    )


def prepara_in_background():
    """Il login può aprirsi subito: il database si prepara mentre si scrive."""
    if getattr(prepara_in_background, "partito", False):
        return
    prepara_in_background.partito = True

    def lavoro():
        global _errore_avvio
        try:
            init_db()
        except Exception as e:
            _errore_avvio = e
        finally:
            _avvio_db.set()

    threading.Thread(target=lavoro, daemon=True).start()


def database_pronto():
    return _avvio_db.is_set()


def errore_avvio():
    return _errore_avvio


def init_db():
    """Crea il database e le tabelle se non esistono. Se esistono, non le tocca."""
    global _schema_pronto
    if _schema_pronto:
        return

    database = DB_CONFIG.get("database") or os.getenv("DATABASE", "db_10.5")
    allegati_scaduti = []
    conn = _connessione_server()
    cursor = conn.cursor()
    try:
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{database}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.execute(f"USE `{database}`")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS appuntamenti (
                id INT AUTO_INCREMENT PRIMARY KEY,
                cliente VARCHAR(255) NOT NULL,
                telefono VARCHAR(50) NOT NULL DEFAULT '',
                data_appuntamento DATE NOT NULL,
                ora_appuntamento TIME NOT NULL,
                operatore VARCHAR(50) NOT NULL DEFAULT '',
                prezzi VARCHAR(255) DEFAULT NULL,
                note TEXT,
                durata_minuti INT DEFAULT 15,
                creato_il TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS note_clienti (
                id INT AUTO_INCREMENT PRIMARY KEY,
                cliente VARCHAR(255) NOT NULL,
                data_nota DATE NOT NULL,
                nota TEXT NOT NULL,
                allegato TEXT DEFAULT NULL,
                creato_il TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        if _colonna_esiste(cursor, "note_clienti", "testo") and not _colonna_esiste(cursor, "note_clienti", "nota"):
            cursor.execute("ALTER TABLE note_clienti CHANGE testo nota TEXT NOT NULL")
        if not _colonna_esiste(cursor, "note_clienti", "allegato"):
            cursor.execute("ALTER TABLE note_clienti ADD COLUMN allegato TEXT DEFAULT NULL")
        if not _colonna_esiste(cursor, "appuntamenti", "servizi_selezionati"):
            cursor.execute("ALTER TABLE appuntamenti ADD COLUMN servizi_selezionati TEXT DEFAULT NULL")
        if not _colonna_esiste(cursor, "appuntamenti", "promemoria_inviato"):
            cursor.execute(
                "ALTER TABLE appuntamenti ADD COLUMN promemoria_inviato TINYINT(1) NOT NULL DEFAULT 0"
            )
        if not _colonna_esiste(cursor, "appuntamenti", "promemoria_dal"):
            cursor.execute(
                "ALTER TABLE appuntamenti ADD COLUMN promemoria_dal DATETIME NULL DEFAULT NULL"
            )
        if not tabella_esiste(cursor, "listino"):
            crea_tabella_listino(cursor)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS utenti (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL,
                email VARCHAR(255) NOT NULL,
                password VARCHAR(255) NOT NULL,
                creato_il TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY idx_email_utenti (email),
                UNIQUE KEY idx_username_utenti (username)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        if not _colonna_esiste(cursor, "utenti", "username"):
            cursor.execute(
                "ALTER TABLE utenti ADD COLUMN username VARCHAR(100) NOT NULL DEFAULT '' AFTER id"
            )
        if _colonna_esiste(cursor, "utenti", "nome"):
            if _colonna_esiste(cursor, "utenti", "cognome"):
                cursor.execute(
                    "UPDATE utenti SET username = TRIM(CONCAT(nome, ' ', cognome)) "
                    "WHERE username = ''"
                )
            else:
                cursor.execute(
                    "UPDATE utenti SET username = nome WHERE username = ''"
                )
            cursor.execute("ALTER TABLE utenti DROP COLUMN nome")
        if _colonna_esiste(cursor, "utenti", "cognome"):
            cursor.execute("ALTER TABLE utenti DROP COLUMN cognome")
        if not _indice_esiste(cursor, "utenti", "idx_username_utenti"):
            cursor.execute(
                "ALTER TABLE utenti ADD UNIQUE KEY idx_username_utenti (username)"
            )
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reset_password (
                id INT AUTO_INCREMENT PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                codice VARCHAR(12) NOT NULL,
                scadenza DATETIME NOT NULL,
                usato TINYINT(1) NOT NULL DEFAULT 0,
                creato_il TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_email_codice (email, codice)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS whatsapp_outbox (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                appointment_id INT NULL,
                `action` VARCHAR(20) NOT NULL,
                phone VARCHAR(50) NOT NULL,
                message TEXT NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                attempts INT NOT NULL DEFAULT 0,
                last_error TEXT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                sending_started_at DATETIME NULL,
                sent_at DATETIME NULL,
                INDEX idx_whatsapp_outbox_status_id (status, id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        # Se il programma si è chiuso durante un invio, l'esito è ambiguo:
        # non ritentare automaticamente e rischiare un messaggio doppio.
        _whatsapp_outbox_recupera_sospesi(cursor)
        da_togliere = _cancella_righe_oltre_tre_anni(cursor)
        conn.commit()
        allegati_scaduti = da_togliere
        _schema_pronto = True
    finally:
        cursor.close()
        conn.close()
    for allegato in allegati_scaduti:
        for percorso in parsa_allegati(allegato):
            elimina_file_allegato(percorso)


def _limite_tre_anni():
    """Il giorno di tre anni fa. Da quella data in poi i dati restano."""
    oggi = date.today()
    try:
        return oggi.replace(year=oggi.year - 3)
    except ValueError:
        return oggi.replace(year=oggi.year - 3, day=28)


def _cancella_righe_oltre_tre_anni(cursor):
    """Toglie appuntamenti e note più vecchi di 3 anni. Restituisce gli allegati da cancellare."""
    limite = _limite_tre_anni()
    cursor.execute(
        "SELECT allegato FROM note_clienti "
        "WHERE data_nota <= %s AND allegato IS NOT NULL AND allegato <> ''",
        (limite,),
    )
    allegati = [riga[0] for riga in cursor.fetchall()]
    cursor.execute("DELETE FROM note_clienti WHERE data_nota <= %s", (limite,))
    cursor.execute("DELETE FROM appuntamenti WHERE data_appuntamento <= %s", (limite,))
    return allegati


def _colonna_esiste(cursor, tabella, colonna):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s",
        (tabella, colonna),
    )
    return cursor.fetchone()[0] > 0


def _indice_esiste(cursor, tabella, indice):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
        (tabella, indice),
    )
    return cursor.fetchone()[0] > 0


def tabella_esiste(cursor, nome):
    """True se la tabella è già nel database corrente."""
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
        (nome,),
    )
    return cursor.fetchone()[0] > 0


def crea_tabella_listino(cursor):
    """Crea la tabella del listino. Da chiamare solo se non esiste."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS listino (
            id INT AUTO_INCREMENT PRIMARY KEY,
            titolo VARCHAR(255) DEFAULT NULL,
            prezzo VARCHAR(50) DEFAULT NULL,
            descrizione TEXT
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)


def get_db_connection():
    """Restituisce una connessione attiva a MySQL usando DB_CONFIG o fallback su .env."""
    init_db()
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except Exception:
        return mysql.connector.connect(
            host=os.getenv("HOST", "localhost"),
            user=os.getenv("USER", "root"),
            password=os.getenv("PASSWORD_ROOT", ""),
            database=os.getenv("DATABASE", ""),
            connection_timeout=DB_CONFIG.get("connection_timeout", 5),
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

def _accoda_messaggio_whatsapp(cursor, app_id, azione, telefono, testo):
    cursor.execute(
        "INSERT INTO whatsapp_outbox "
        "(appointment_id, `action`, phone, message, status) VALUES (%s, %s, %s, %s, 'pending')",
        (app_id, azione, str(telefono or "").strip(), str(testo)),
    )


def _togli_promemoria_in_coda(cursor, app_id):
    """Un promemoria non ancora partito non deve restare se l'appuntamento cambia o sparisce."""
    cursor.execute(
        "DELETE FROM whatsapp_outbox "
        "WHERE appointment_id = %s AND `action` = 'promemoria' AND status <> 'sending'",
        (int(app_id),),
    )


def accoda_promemoria_whatsapp(app_id, telefono, testo):
    """Salva il promemoria in coda, una sola volta, finché non viene inviato."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM whatsapp_outbox "
            "WHERE appointment_id = %s AND `action` = 'promemoria' LIMIT 1",
            (int(app_id),),
        )
        if cursor.fetchone():
            return False
        _accoda_messaggio_whatsapp(cursor, int(app_id), "promemoria", telefono, testo)
        conn.commit()
        return True
    finally:
        cursor.close()
        conn.close()


def promemoria_in_coda():
    """Vero se c'è almeno un promemoria salvato e non ancora inviato."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT 1 FROM whatsapp_outbox "
            "WHERE `action` = 'promemoria' AND status IN ('pending', 'sending') LIMIT 1"
        )
        return cursor.fetchone() is not None
    finally:
        cursor.close()
        conn.close()


def _whatsapp_outbox_recupera_sospesi(cursor):
    """Un invio lasciato a metà da un programma già chiuso torna in attesa."""
    cursor.execute(
        "UPDATE whatsapp_outbox SET status = 'pending', "
        "last_error = 'Invio interrotto: rimesso in attesa.', "
        "sending_started_at = NULL "
        "WHERE status = 'sending' "
        "AND sending_started_at < DATE_SUB(NOW(), INTERVAL 2 MINUTE)"
    )


def whatsapp_outbox_sblocca_interrotti():
    """Chiamata solo quando nessun invio è in corso: li rimette in attesa."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE whatsapp_outbox SET status = 'pending', "
            "last_error = 'Invio interrotto: rimesso in attesa.', "
            "sending_started_at = NULL WHERE status = 'sending'"
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_rimetti_in_attesa():
    """Recupera un solo «invio in corso» rimasto bloccato.

    Gli stati «incerto» e «non confermato» non si toccano: rimetterli in coda
    da soli può far partire un duplicato. Si risolvono a mano dalla coda.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE whatsapp_outbox SET status = 'pending', "
            "last_error = 'Invio interrotto: rimesso in attesa.', "
            "sending_started_at = NULL WHERE status = 'sending'"
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_prossimo(escludi=()):
    """Riserva il più vecchio messaggio in attesa; un solo invio per volta."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        esclusi = [int(voce) for voce in escludi]
        filtro = ""
        parametri = []
        if esclusi:
            filtro = " AND o.id NOT IN (" + ", ".join(["%s"] * len(esclusi)) + ")"
            parametri = esclusi
        cursor.execute(
            f"""
            SELECT o.id, o.appointment_id, o.`action`, o.phone, o.message
            FROM whatsapp_outbox AS o
            WHERE o.status = 'pending'{filtro}
              AND NOT EXISTS (
                  SELECT 1 FROM whatsapp_outbox AS precedente
                  WHERE precedente.id < o.id
                    AND precedente.status IN ('pending', 'sending')
                    {"AND precedente.id NOT IN (" + ", ".join(["%s"] * len(esclusi)) + ")" if esclusi else ""}
              )
            ORDER BY o.id
            LIMIT 1
            FOR UPDATE
            """,
            parametri + parametri,
        )
        messaggio = cursor.fetchone()
        if messaggio is None:
            conn.commit()
            return None
        cursor.execute(
            "UPDATE whatsapp_outbox SET status = 'sending', attempts = attempts + 1, "
            "sending_started_at = NOW(), last_error = NULL WHERE id = %s AND status = 'pending'",
            (messaggio["id"],),
        )
        conn.commit()
        return messaggio
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_imposta(id_messaggio, stato, errore=None):
    if stato not in ("sent", "uncertain", "failed", "pending"):
        raise ValueError("Stato della coda WhatsApp non valido.")
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if stato == "sent":
            cursor.execute(
                "DELETE FROM whatsapp_outbox WHERE id = %s",
                (int(id_messaggio),),
            )
        else:
            cursor.execute(
                "UPDATE whatsapp_outbox SET status = %s, last_error = %s, "
                "sending_started_at = NULL WHERE id = %s",
                (stato, errore, int(id_messaggio)),
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_riepilogo():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        _whatsapp_outbox_recupera_sospesi(cursor)
        conn.commit()
        cursor.execute(
            "SELECT status, COUNT(*) FROM whatsapp_outbox "
            "WHERE status <> 'sent' GROUP BY status"
        )
        return {stato: int(numero) for stato, numero in cursor.fetchall()}
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_aperti(limite=100):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        _whatsapp_outbox_recupera_sospesi(cursor)
        conn.commit()
        cursor.execute(
            "SELECT id, appointment_id, `action`, phone, message, status, attempts, last_error, created_at "
            "FROM whatsapp_outbox WHERE status <> 'sent' ORDER BY id LIMIT %s",
            (max(1, min(int(limite), 500)),),
        )
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_risolvi(id_messaggio, esito):
    """Risoluzione manuale dei casi incerti: riprova o conferma già inviato."""
    if esito not in ("retry", "sent"):
        raise ValueError("Risoluzione della coda WhatsApp non valida.")
    dettaglio = (
        "Ritentativo richiesto manualmente."
        if esito == "retry"
        else "Confermato manualmente in WhatsApp."
    )
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if esito == "sent":
            cursor.execute(
                "DELETE FROM whatsapp_outbox "
                "WHERE id = %s AND status IN ('uncertain', 'failed')",
                (int(id_messaggio),),
            )
        else:
            cursor.execute(
                "UPDATE whatsapp_outbox SET status = 'pending', last_error = %s, "
                "sending_started_at = NULL WHERE id = %s AND status IN ('uncertain', 'failed')",
                (dettaglio, int(id_messaggio)),
            )
        if cursor.rowcount != 1:
            raise ValueError("Il messaggio è cambiato stato. Riapri la coda e ricontrolla.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def whatsapp_outbox_elimina(id_messaggio):
    """Toglie dalla coda un messaggio non ancora inviato, solo su richiesta esplicita."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM whatsapp_outbox WHERE id = %s AND status = 'pending'",
            (int(id_messaggio),),
        )
        if cursor.rowcount != 1:
            raise ValueError("Il messaggio è già partito o è cambiato stato. Riapri la coda.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def add_appuntamento(cliente, telefono, data, ora, note, operatore="Mario", messaggio_whatsapp=None):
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
        nuovo_id = cursor.lastrowid
        if messaggio_whatsapp:
            _accoda_messaggio_whatsapp(
                cursor, nuovo_id, "nuovo", telefono, messaggio_whatsapp
            )
        conn.commit()
        if not nuovo_id:
            raise RuntimeError("Impossibile recuperare l'appuntamento appena inserito.")
        return nuovo_id
    finally:
        cursor.close()
        conn.close()

def _hhmm(valore):
    """Riduce un orario a HH:MM, da testo, da TIME o da timedelta."""
    if isinstance(valore, timedelta):
        totale = int(valore.total_seconds()) % 86400
        return f"{totale // 3600:02d}:{(totale % 3600) // 60:02d}"
    testo = str(valore or "").strip()
    if " " in testo:
        testo = testo.split()[-1]
    parti = testo.split(":")
    if len(parti) < 2:
        return ""
    try:
        return f"{int(parti[0]):02d}:{int(parti[1]):02d}"
    except ValueError:
        return ""


def sotto_le_ventiquattro_ore(data, ora, adesso=None):
    """Vero se manca meno di 24 ore: basta la conferma o lo spostamento."""
    adesso = adesso or datetime.now()
    try:
        inizio = datetime.strptime(f"{str(data or '')[:10]} {_hhmm(ora)}", "%Y-%m-%d %H:%M")
    except ValueError:
        return True
    return adesso >= inizio - timedelta(hours=24)


def update_appuntamento(
    app_id, cliente, telefono, data, ora, note, operatore="Mario", totale=None,
    messaggio_whatsapp=None,
):
    """Aggiorna l'appuntamento. Il prezzo già salvato non viene toccato.

    Se cambiano il giorno o l'ora, il promemoria può partire di nuovo.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT data_appuntamento, ora_appuntamento FROM appuntamenti WHERE id = %s",
            (int(app_id),),
        )
        riga = cursor.fetchone()
        spostato = False
        if riga:
            data_vecchia = str(riga[0] or "")[:10]
            spostato = data_vecchia != str(data or "")[:10] or _hhmm(riga[1]) != _hhmm(ora)
        if spostato:
            gia_coperto = 1 if sotto_le_ventiquattro_ore(data, ora) else 0
            cursor.execute(
                """
                UPDATE appuntamenti
                SET cliente = %s,
                    telefono = %s,
                    data_appuntamento = %s,
                    ora_appuntamento = %s,
                    note = %s,
                    operatore = %s,
                    promemoria_inviato = %s,
                    promemoria_dal = NOW()
                WHERE id = %s
                """,
                (cliente, telefono, data, ora, note, operatore, gia_coperto, int(app_id)),
            )
        else:
            cursor.execute(
                """
                UPDATE appuntamenti
                SET cliente = %s,
                    telefono = %s,
                    data_appuntamento = %s,
                    ora_appuntamento = %s,
                    note = %s,
                    operatore = %s
                WHERE id = %s
                """,
                (cliente, telefono, data, ora, note, operatore, int(app_id)),
            )
        if spostato:
            _togli_promemoria_in_coda(cursor, app_id)
        if riga and messaggio_whatsapp:
            _accoda_messaggio_whatsapp(
                cursor, int(app_id), "modifica", telefono, messaggio_whatsapp
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

def delete_appuntamento(app_id, telefono_whatsapp=None, messaggio_whatsapp=None):
    """Elimina un appuntamento tramite il suo ID.
    Se quel giorno non resta nessun appuntamento, cancella anche la nota del cliente."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cliente = None
    data_iso = None
    try:
        cursor.execute(
            "SELECT cliente, data_appuntamento FROM appuntamenti WHERE id = %s",
            (app_id,),
        )
        riga = cursor.fetchone()
        if riga:
            cliente = riga[0]
            data_iso = str(riga[1])[:10] if riga[1] else None
        if riga and messaggio_whatsapp:
            _accoda_messaggio_whatsapp(
                cursor, int(app_id), "eliminazione", telefono_whatsapp or "", messaggio_whatsapp
            )
        _togli_promemoria_in_coda(cursor, app_id)
        cursor.execute("DELETE FROM appuntamenti WHERE id = %s", (app_id,))
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    if cliente and data_iso:
        for nome in _nomi_stessa_persona(cliente):
            if not cliente_ha_appuntamento_in_data(nome, data_iso):
                elimina_nota_paziente(nome, data_iso)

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

SEP_ALLEGATI = "\n"


def parsa_allegati(valore):
    """Normalizza un allegato in una lista di percorsi relativi."""
    if not valore:
        return []
    if isinstance(valore, (list, tuple)):
        risultato = []
        for v in valore:
            if not v:
                continue
            v = str(v).strip()
            if SEP_ALLEGATI in v:
                risultato.extend(x.strip() for x in v.split(SEP_ALLEGATI) if x.strip())
            else:
                risultato.append(v)
        return risultato
    return [x.strip() for x in str(valore).split(SEP_ALLEGATI) if x.strip()]


def unisci_allegati(lista):
    elenco = parsa_allegati(lista)
    return SEP_ALLEGATI.join(elenco) if elenco else None


def nome_originale_allegato(percorso_relativo):
    import re
    if not percorso_relativo:
        return ""
    nome = os.path.basename(str(percorso_relativo).replace("/", os.sep))
    m = re.search(r"_\d{4}-\d{2}-\d{2}_(.+)$", nome)
    return m.group(1) if m else nome


def _normalizza_nome_file(nome):
    import re
    nome = re.sub(r"[^\w\-. ]+", "_", nome)
    nome = nome.strip().replace(" ", "_")
    if len(nome) > 150:
        base, ext = os.path.splitext(nome)
        nome = base[:140] + ext
    return nome


def copia_allegato(percorso_sorgente, cliente_nome, data_iso, nome_finale=None):
    """Copia il file in allegati/ e restituisce il percorso relativo."""
    if not percorso_sorgente or not os.path.isfile(percorso_sorgente):
        return None
    import shutil
    nome_orig = nome_finale or os.path.basename(percorso_sorgente)
    estensione = os.path.splitext(nome_orig)[1].lower()
    nome_base = _normalizza_nome_file(f"{cliente_nome}_{data_iso}_{nome_orig}")
    cartella = os.path.join(radice(), "allegati")
    os.makedirs(cartella, exist_ok=True)
    destinazione = os.path.join(cartella, nome_base)
    contatore = 1
    while os.path.exists(destinazione):
        nome_base = _normalizza_nome_file(f"{cliente_nome}_{data_iso}_{contatore}{estensione}")
        destinazione = os.path.join(cartella, nome_base)
        contatore += 1
    shutil.copy2(percorso_sorgente, destinazione)
    return "allegati/" + nome_base


def percorso_allegato_assoluto(percorso_relativo):
    if not percorso_relativo:
        return None
    rel = str(percorso_relativo).replace("/", os.sep)
    percorso = os.path.join(radice(), rel)
    return percorso if os.path.isfile(percorso) else None


def elimina_file_allegato(percorso_relativo):
    percorso = percorso_allegato_assoluto(percorso_relativo)
    if percorso and os.path.isfile(percorso):
        try:
            os.remove(percorso)
        except Exception:
            pass


def _telefono_chiave(telefono):
    """Cifre del telefono, senza zeri iniziali e senza il prefisso 39."""
    tel = "".join(c for c in str(telefono or "") if c.isdigit()).lstrip("0")
    if tel.startswith("39") and len(tel) > 10:
        tel = tel[2:]
    return tel


def _stesso_telefono(primo, secondo):
    """True se i due numeri sono lo stesso, anche con spazi o prefisso diversi."""
    a = _telefono_chiave(primo)
    b = _telefono_chiave(secondo)
    if a == b:
        return True
    if len(a) >= 9 and len(b) >= 9 and (a.endswith(b) or b.endswith(a)):
        return True
    return False


def _parole_nome(nome):
    """Parole del nome, in ordine alfabetico e senza distinzione di maiuscole."""
    return tuple(sorted(w.lower() for w in str(nome or "").split() if w))


def chiave_univoca_persona(cliente_nome, telefono=""):
    return (" ".join(_parole_nome(cliente_nome)), _telefono_chiave(telefono))


def rinomina_persona(nome_vecchio, telefono, nome_nuovo):
    """Scrive il nome nuovo su ogni appuntamento passato e futuro di quella persona.

    La persona è il telefono insieme al nome com'era prima. Si aggiornano anche
    gli appuntamenti senza numero, se per quel nome c'è un solo telefono.
    Un altro cliente con lo stesso telefono e un nome diverso resta com'è.
    """
    nuovo = " ".join(str(nome_nuovo or "").split())
    vecchio = " ".join(str(nome_vecchio or "").split())
    if not nuovo or not vecchio or nuovo == vecchio:
        return 0
    parole = _parole_nome(vecchio)
    if not parole:
        return 0
    tel = _telefono_chiave(telefono)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, cliente, telefono FROM appuntamenti")
        righe = cursor.fetchall()
        candidati = []
        telefoni_pieni = set()
        for app_id, cliente, tel_riga in righe:
            if _parole_nome(cliente) != parole:
                continue
            chiave = _telefono_chiave(tel_riga)
            candidati.append((app_id, str(cliente or "").strip(), chiave))
            if chiave:
                telefoni_pieni.add(chiave)
        solo_questo_numero = bool(tel) and all(_stesso_telefono(chiave, tel) for chiave in telefoni_pieni)
        ids = []
        nomi_nostri = set()
        for app_id, cliente, chiave in candidati:
            stesso = _stesso_telefono(chiave, tel) if chiave or tel else True
            if not stesso and chiave == "" and solo_questo_numero:
                stesso = True
            if not stesso:
                continue
            ids.append(app_id)
            nomi_nostri.add(cliente)
        lasciati = {
            cliente.lower()
            for app_id, cliente, _chiave in candidati
            if app_id not in set(ids)
        }
        for app_id in ids:
            cursor.execute(
                "UPDATE appuntamenti SET cliente = %s WHERE id = %s",
                (nuovo, app_id),
            )
        for nome in nomi_nostri:
            if not nome or nome.lower() in lasciati:
                continue
            cursor.execute(
                "UPDATE note_clienti SET cliente = %s WHERE LOWER(TRIM(cliente)) = LOWER(%s)",
                (nuovo, nome),
            )
        conn.commit()
        return len(ids)
    finally:
        cursor.close()
        conn.close()


def _nome_piu_curato(insieme_nomi):
    curato = [n for n in insieme_nomi if any(c.isupper() for c in n)]
    if curato:
        return sorted(curato, key=len)[-1]
    return sorted(insieme_nomi)[0]


def cliente_ha_appuntamento_in_data(cliente_nome, data_iso):
    if not cliente_nome:
        return False
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT COUNT(*) FROM appuntamenti
            WHERE LOWER(TRIM(cliente)) = LOWER(%s) AND data_appuntamento = %s
            """,
            (cliente_nome.strip(), str(data_iso)),
        )
        return cursor.fetchone()[0] > 0
    finally:
        cursor.close()
        conn.close()


def salva_nota_paziente(cliente_nome, testo_nota, data_nota=None, allegato=None):
    """Salva o aggiorna la nota del cliente in un giorno. Si può creare solo se quel giorno ha un appuntamento."""
    data_iso = str(data_nota).strip() if data_nota else date.today().isoformat()
    nome = (cliente_nome or "").strip()
    testo = (testo_nota or "").strip()
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id, allegato FROM note_clienti WHERE LOWER(cliente) = LOWER(%s) AND data_nota = %s ORDER BY id DESC LIMIT 1",
            (nome, data_iso),
        )
        riga = cursor.fetchone()
        if riga is None and not cliente_ha_appuntamento_in_data(nome, data_iso):
            raise ValueError(
                "Il cliente non ha alcun appuntamento in questa data: impossibile aggiungere la nota."
            )
        if riga:
            riga_id = riga[0]
            allegato_prec = riga[1] if len(riga) > 1 else None
            if allegato is None:
                cursor.execute(
                    "UPDATE note_clienti SET nota = %s, creato_il = CURRENT_TIMESTAMP WHERE id = %s",
                    (testo, riga_id),
                )
            else:
                nuovi = parsa_allegati(allegato)
                cursor.execute(
                    "UPDATE note_clienti SET nota = %s, allegato = %s, creato_il = CURRENT_TIMESTAMP WHERE id = %s",
                    (testo, unisci_allegati(nuovi), riga_id),
                )
                for vecchio in parsa_allegati(allegato_prec):
                    if vecchio not in nuovi:
                        elimina_file_allegato(vecchio)
            cursor.execute(
                "DELETE FROM note_clienti WHERE LOWER(cliente) = LOWER(%s) AND data_nota = %s AND id <> %s",
                (nome, data_iso, riga_id),
            )
        else:
            cursor.execute(
                "INSERT INTO note_clienti (cliente, data_nota, nota, allegato) VALUES (%s, %s, %s, %s)",
                (nome, data_iso, testo, unisci_allegati(allegato)),
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def elimina_riga_nota_paziente(cliente_nome, data_nota):
    if not cliente_nome or not data_nota:
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM note_clienti WHERE LOWER(cliente) = LOWER(%s) AND data_nota = %s",
            (cliente_nome.strip(), str(data_nota)),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def elimina_nota_paziente(cliente_nome, data_nota=None):
    if not cliente_nome:
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if data_nota is None:
            cursor.execute(
                "SELECT allegato FROM note_clienti WHERE LOWER(cliente) = LOWER(%s)",
                (cliente_nome.strip(),),
            )
            righe = cursor.fetchall()
            cursor.execute(
                "DELETE FROM note_clienti WHERE LOWER(cliente) = LOWER(%s)",
                (cliente_nome.strip(),),
            )
        else:
            cursor.execute(
                "SELECT allegato FROM note_clienti WHERE LOWER(cliente) = LOWER(%s) AND data_nota = %s",
                (cliente_nome.strip(), str(data_nota)),
            )
            righe = cursor.fetchall()
            cursor.execute(
                "DELETE FROM note_clienti WHERE LOWER(cliente) = LOWER(%s) AND data_nota = %s",
                (cliente_nome.strip(), str(data_nota)),
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    for riga in righe:
        if riga and riga[0]:
            for percorso in parsa_allegati(riga[0]):
                elimina_file_allegato(percorso)


def _nomi_stessa_persona(cliente_nome):
    """Nomi salvati che sono la stessa persona (stesse parole, anche in ordine diverso)."""
    attesi = tuple(sorted(w.lower() for w in (cliente_nome or "").split() if w))
    if not attesi:
        return []
    conn = get_db_connection()
    cursor = conn.cursor()
    trovati = []
    try:
        for tabella in ("appuntamenti", "note_clienti"):
            cursor.execute(f"SELECT DISTINCT cliente FROM {tabella}")
            for (nome,) in cursor.fetchall():
                if not nome or nome in trovati:
                    continue
                parole = tuple(sorted(w.lower() for w in str(nome).split() if w))
                if parole == attesi:
                    trovati.append(nome)
    finally:
        cursor.close()
        conn.close()
    base = (cliente_nome or "").strip()
    if base and base not in trovati:
        trovati.append(base)
    return trovati


def sincronizza_nota_giorno(cliente_nome, data_nota, testo, app_id=None):
    """La nota del giorno è la stessa in cartella, agenda e tabella clienti.

    Se arriva un appuntamento preciso, si aggiorna solo quello: un altro
    appuntamento della stessa persona tiene la sua nota.
    """
    nome = (cliente_nome or "").strip()
    data_iso = str(data_nota or "")[:10]
    if not nome or not data_iso:
        return
    testo_pulito = (testo or "").strip()
    nomi = _nomi_stessa_persona(nome)
    if testo_pulito:
        salvato = False
        ultimo_errore = None
        for candidato in nomi:
            try:
                salva_nota_paziente(candidato, testo_pulito, data_nota=data_iso)
                salvato = True
            except ValueError as errore:
                ultimo_errore = errore
        if not salvato and ultimo_errore is not None:
            raise ultimo_errore
    else:
        for candidato in nomi:
            elimina_nota_paziente(candidato, data_iso)
    if app_id:
        aggiorna_nota_appuntamento(app_id, testo_pulito)
    else:
        aggiorna_nota_persona_nel_giorno(nome, data_iso, testo_pulito)


def aggiorna_nota_appuntamento(app_id, nota):
    """Scrive la nota solo su questo appuntamento."""
    if not app_id:
        return 0
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE appuntamenti SET note = %s WHERE id = %s",
            (str(nota).strip(), int(app_id)),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        cursor.close()
        conn.close()


def aggiorna_nota_persona_nel_giorno(cliente_nome, data_iso, nota):
    """Allinea gli appuntamenti di quella persona in quel giorno alla nota della cartella."""
    nomi = {str(nome or "").strip().lower() for nome in _nomi_stessa_persona(cliente_nome)}
    if not nomi or not data_iso:
        return 0
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id, cliente FROM appuntamenti WHERE data_appuntamento = %s",
            (str(data_iso)[:10],),
        )
        aggiornati = 0
        testo = str(nota or "").strip()
        for app_id, cliente in cursor.fetchall():
            if str(cliente or "").strip().lower() not in nomi:
                continue
            cursor.execute(
                "UPDATE appuntamenti SET note = %s WHERE id = %s",
                (testo, app_id),
            )
            aggiornati += cursor.rowcount
        conn.commit()
        return aggiornati
    finally:
        cursor.close()
        conn.close()


def aggiorna_nota_appuntamenti_oggi(cliente_nome, nota, data_nota=None, allegato=None, app_id=None):
    """La nota del giorno segue la persona. Con un id si aggiorna solo quell'appuntamento."""
    del allegato
    if app_id:
        return aggiorna_nota_appuntamento(app_id, nota)
    data_iso = str(data_nota).strip()[:10] if data_nota else date.today().isoformat()
    return aggiorna_nota_persona_nel_giorno(cliente_nome, data_iso, nota)


def get_nota_paziente(cliente_nome, con_ora=False):
    """Cronologia note: (data GG-MM-AAAA, testo, allegati) e, se richiesto, l'ora di caricamento."""
    if not cliente_nome:
        return []
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        parole = [w.lower() for w in cliente_nome.strip().split() if w]
        if not parole:
            return []
        condizioni = " AND ".join(["LOWER(cliente) LIKE LOWER(%s)"] * len(parole))
        cursor.execute(
            f"""
            SELECT data_nota, nota, allegato, creato_il, cliente FROM note_clienti
            WHERE {condizioni}
            ORDER BY data_nota DESC, id DESC
            """,
            tuple(f"%{p}%" for p in parole),
        )
        attese = frozenset(parole)
        note = []
        for riga in cursor.fetchall():
            parole_nota = frozenset(w.lower() for w in str(riga[4] or "").split())
            if attese and not attese.issubset(parole_nota):
                continue
            data_nota = riga[0]
            if isinstance(data_nota, date):
                data_str = data_nota.strftime("%d-%m-%Y")
            else:
                data_str = str(data_nota)
                parti = data_str.split("-")
                if len(parti) == 3 and len(parti[0]) == 4:
                    data_str = f"{parti[2]}-{parti[1]}-{parti[0]}"
            allegati = parsa_allegati(riga[2] if len(riga) > 2 else None)
            voce = (data_str, str(riga[1] or "").strip(), allegati or None)
            if con_ora:
                voce = (*voce, riga[3] if len(riga) > 3 else None)
            note.append(voce)
        return note
    finally:
        cursor.close()
        conn.close()


def get_note_paziente(nome):
    """Compatibilità: stesse note, come (data ISO, testo)."""
    risultato = []
    for voce in get_nota_paziente(nome):
        data_str, testo = voce[0], voce[1]
        parti = str(data_str).split("-")
        if len(parti) == 3 and len(parti[2]) == 4:
            data_str = f"{parti[2]}-{parti[1]}-{parti[0]}"
        if testo:
            risultato.append((data_str, testo))
    return risultato


def aggiorna_prezzo_appuntamento(app_id, nuovo_prezzo, servizi=None):
    """Aggiorna il prezzo e, se indicati, i servizi già scelti per quell'appuntamento."""
    if isinstance(nuovo_prezzo, str):
        nuovo_prezzo = nuovo_prezzo.replace("€", "").replace(",", ".").strip()

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if servizi is None:
            cursor.execute(
                "UPDATE appuntamenti SET prezzi = %s WHERE id = %s",
                (float(nuovo_prezzo), int(app_id)),
            )
        else:
            cursor.execute(
                "UPDATE appuntamenti SET prezzi = %s, servizi_selezionati = %s WHERE id = %s",
                (float(nuovo_prezzo), json.dumps(servizi, ensure_ascii=False), int(app_id)),
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def segna_promemoria_inviato(app_id):
    """Il promemoria WhatsApp di un appuntamento si invia una sola volta."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE appuntamenti SET promemoria_inviato = 1 WHERE id = %s",
            (int(app_id),),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


_ITERAZIONI_PBKDF2 = 180000


def _hash_password(password, salt_hex=None):
    """Hash della password con sale casuale. In tabella non resta mai in chiaro."""
    import hashlib
    import secrets
    if salt_hex is None:
        salt_hex = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        _ITERAZIONI_PBKDF2,
    ).hex()
    return f"{salt_hex}${digest}"


def _verifica_password(password, stored):
    import hashlib
    import secrets
    try:
        salt_hex, digest = (stored or "").split("$", 1)
        nuovo = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            _ITERAZIONI_PBKDF2,
        ).hex()
        return secrets.compare_digest(nuovo, digest)
    except Exception:
        return False


def registra_utente(username, email, password):
    """Crea un account. Ritorna (messaggio_errore, None) oppure (None, utente)."""
    email = (email or "").strip().lower()
    username = (username or "").strip()
    if not username or not email or not password:
        return "Compila tutti i campi.", None
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM utenti WHERE email = %s", (email,))
        if cursor.fetchone():
            return "Esiste già un account con questa email.", None
        cursor.execute("SELECT id FROM utenti WHERE username = %s", (username,))
        if cursor.fetchone():
            return "Questo username è già in uso.", None
        cursor.execute(
            "INSERT INTO utenti (username, email, password) VALUES (%s, %s, %s)",
            (username, email, _hash_password(password)),
        )
        conn.commit()
        return None, {
            "id": cursor.lastrowid or 0,
            "username": username,
            "email": email,
        }
    except Exception as e:
        conn.rollback()
        return f"Errore durante la registrazione: {e}", None
    finally:
        cursor.close()
        conn.close()


def verifica_login(username, password):
    """Ritorna (esito, utente). esito è ok, username, password o campi."""
    username = (username or "").strip()
    if not username or not password:
        return "campi", None
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM utenti WHERE username = %s", (username,))
        riga = cursor.fetchone()
        if not riga:
            return "username", None
        if not _verifica_password(password, riga.get("password") or ""):
            return "password", None
        return "ok", {
            "id": riga.get("id"),
            "username": riga.get("username"),
            "email": riga.get("email"),
        }
    finally:
        cursor.close()
        conn.close()


def crea_codice_reset(email):
    """Codice a 6 cifre, valido 15 minuti. None se l'email non è registrata."""
    import secrets
    email = (email or "").strip().lower()
    if not email:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT 1 FROM utenti WHERE email = %s LIMIT 1", (email,))
        if cursor.fetchone() is None:
            return None
        codice = f"{secrets.randbelow(1000000):06d}"
        scadenza = datetime.now() + timedelta(minutes=15)
        cursor.execute(
            "DELETE FROM reset_password WHERE email = %s OR scadenza < NOW()",
            (email,),
        )
        cursor.execute(
            "INSERT INTO reset_password (email, codice, scadenza) VALUES (%s, %s, %s)",
            (email, codice, scadenza),
        )
        conn.commit()
        return codice
    finally:
        cursor.close()
        conn.close()


def verifica_codice_reset(email, codice):
    email = (email or "").strip().lower()
    codice = (codice or "").strip()
    if not email or not codice:
        return False
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT 1 FROM reset_password "
            "WHERE email = %s AND codice = %s AND usato = 0 AND scadenza > NOW() "
            "LIMIT 1",
            (email, codice),
        )
        return cursor.fetchone() is not None
    finally:
        cursor.close()
        conn.close()


def resetta_password(email, codice, nuova_password):
    email = (email or "").strip().lower()
    codice = (codice or "").strip()
    if not email or not codice:
        return "Codice di recupero mancante."
    if not nuova_password or len(nuova_password) < 6:
        return "La password deve avere almeno 6 caratteri."
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM reset_password "
            "WHERE email = %s AND codice = %s AND usato = 0 AND scadenza > NOW() "
            "LIMIT 1",
            (email, codice),
        )
        if cursor.fetchone() is None:
            return "Codice errato o scaduto. Richiedine uno nuovo."
        cursor.execute(
            "UPDATE utenti SET password = %s WHERE email = %s",
            (_hash_password(nuova_password), email),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return "Account non trovato."
        cursor.execute(
            "UPDATE reset_password SET usato = 1 WHERE email = %s AND codice = %s",
            (email, codice),
        )
        conn.commit()
        return None
    finally:
        cursor.close()
        conn.close()
