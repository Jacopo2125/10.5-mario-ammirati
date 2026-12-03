"""Invio seriale e persistente dei messaggi accodati dall'agenda."""

import socket
import sys

from core import db
from appuntamenti.whatsapp_mac import InvioMacIncerto


def rete_whatsapp_disponibile():
    """Controllo rapido della connettività prima di toccare WhatsApp."""
    try:
        with socket.create_connection(("web.whatsapp.com", 443), timeout=3):
            return True
    except OSError:
        return False


def invia_messaggi_in_coda(progresso=None, arresto=None):
    """Invia in ordine finché la rete regge o un esito richiede controllo."""
    from appuntamenti.invio_whatsapp import (
        apri_lotto_whatsapp,
        chiudi_lotto_whatsapp,
        invia_promemoria_whatsapp,
    )

    inviati = 0
    # Gli invii incerti NON si rimettono in coda da soli: un doppione è
    # peggio di un messaggio in ritardo. Restano «da verificare» finché
    # non li si conferma o li si rimette in attesa a mano dalla coda.
    riepilogo = db.whatsapp_outbox_riepilogo()
    totale = riepilogo.get("pending", 0)
    if not totale and not riepilogo.get("sending", 0):
        return {"esito": "vuota", "conteggio": 0}
    if sys.platform != "darwin" and not rete_whatsapp_disponibile():
        return {"esito": "offline", "conteggio": 0}
    lotto_aperto = False
    try:
        apri_lotto_whatsapp()
        lotto_aperto = True
        # Il blocco è nostro: un «invio in corso» rimasto nel database è di un programma già chiuso.
        db.whatsapp_outbox_sblocca_interrotti()
        gia_provati = set()
        while arresto is None or not arresto.is_set():
            messaggio = db.whatsapp_outbox_prossimo(gia_provati)
            if messaggio is None:
                return {"esito": "sent" if inviati else "vuota", "conteggio": inviati}
            if arresto is not None and arresto.is_set():
                db.whatsapp_outbox_imposta(messaggio["id"], "pending")
                break

            try:
                if progresso is not None:
                    inizia_messaggio = getattr(progresso, "inizia_messaggio", None)
                    if inizia_messaggio is not None:
                        inizia_messaggio(inviati, totale)
                riuscito = invia_promemoria_whatsapp(
                    messaggio["phone"], messaggio["message"], progresso
                )
            except InvioMacIncerto as errore:
                db.whatsapp_outbox_imposta(messaggio["id"], "uncertain", str(errore))
                return {"esito": "da_verificare", "conteggio": inviati}
            except Exception as errore:
                riuscito = False
                dettaglio = str(errore)
            else:
                dettaglio = ""

            if riuscito:
                # La UI automatizzata conferma l'accettazione da parte di WhatsApp,
                # non la consegna al telefono del destinatario.
                db.whatsapp_outbox_imposta(messaggio["id"], "sent")
                if messaggio.get("action") == "promemoria" and messaggio.get("appointment_id"):
                    db.segna_promemoria_inviato(messaggio["appointment_id"])
                inviati += 1
                continue

            # Torna in attesa da solo. In questo giro non si riprova subito,
            # così un invio che non parte non blocca la coda.
            if not dettaglio:
                try:
                    from appuntamenti.invio_whatsapp import _ultimo_motivo_invio

                    if _ultimo_motivo_invio == "collegamento_web":
                        db.whatsapp_outbox_imposta(
                            messaggio["id"], "pending",
                            "Collega WhatsApp Web dalla finestra della coda.",
                        )
                        return {"esito": "collegamento_web", "conteggio": inviati}
                    dettaglio = _ultimo_motivo_invio or "WhatsApp non ha confermato l'invio."
                except Exception:
                    dettaglio = "WhatsApp non ha confermato l'invio."
            db.whatsapp_outbox_imposta(messaggio["id"], "pending", dettaglio)
            if sys.platform == "darwin":
                return {"esito": "in_attesa", "conteggio": inviati, "errore": dettaglio}
            gia_provati.add(messaggio["id"])
            continue

        return {"esito": "arresto", "conteggio": inviati}
    except TimeoutError:
        return {"esito": "occupato", "conteggio": inviati}
    finally:
        if lotto_aperto:
            chiudi_lotto_whatsapp()
