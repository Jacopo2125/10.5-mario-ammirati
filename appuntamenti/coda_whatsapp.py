"""Invio seriale e persistente dei messaggi accodati dall'agenda."""

import socket

from core import db


def rete_whatsapp_disponibile():
    """Controllo rapido della connettività prima di toccare WhatsApp."""
    try:
        with socket.create_connection(("web.whatsapp.com", 443), timeout=3):
            return True
    except OSError:
        return False


def invia_messaggi_in_coda(progresso=None, arresto=None):
    """Invia in ordine finché la rete regge o un esito richiede controllo."""
    from appuntamenti.nuovo_appuntamento import (
        apri_lotto_whatsapp,
        chiudi_lotto_whatsapp,
        invia_promemoria_whatsapp,
    )

    inviati = 0
    riepilogo = db.whatsapp_outbox_riepilogo()
    totale = riepilogo.get("pending", 0)
    if not totale and not riepilogo.get("sending", 0):
        return {"esito": "vuota", "conteggio": 0}
    if not rete_whatsapp_disponibile():
        return {"esito": "offline", "conteggio": 0}
    lotto_aperto = False
    try:
        apri_lotto_whatsapp()
        lotto_aperto = True
        # Il blocco è nostro: un «invio in corso» rimasto nel database è di un programma già chiuso.
        db.whatsapp_outbox_sblocca_interrotti()
        while arresto is None or not arresto.is_set():
            messaggio = db.whatsapp_outbox_prossimo()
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
            except Exception as errore:
                riuscito = False
                dettaglio = str(errore)
            else:
                dettaglio = ""

            if riuscito:
                # La UI automatizzata conferma l'accettazione da parte di WhatsApp,
                # non la consegna al telefono del destinatario.
                db.whatsapp_outbox_imposta(messaggio["id"], "sent")
                inviati += 1
                continue

            # Questo messaggio non si rimanda da solo: potrebbe essere già uscito.
            # Quelli accodati dopo si inviano lo stesso.
            if not dettaglio:
                try:
                    from appuntamenti.nuovo_appuntamento import _ultimo_motivo_invio

                    if _ultimo_motivo_invio == "collegamento_web":
                        db.whatsapp_outbox_imposta(
                            messaggio["id"], "pending",
                            "Collega WhatsApp Web dalla finestra della coda.",
                        )
                        return {"esito": "collegamento_web", "conteggio": inviati}
                    dettaglio = _ultimo_motivo_invio or "WhatsApp non ha confermato l'invio."
                except Exception:
                    dettaglio = "WhatsApp non ha confermato l'invio."
            db.whatsapp_outbox_imposta(messaggio["id"], "uncertain", dettaglio)

        return {"esito": "arresto", "conteggio": inviati}
    except TimeoutError:
        return {"esito": "occupato", "conteggio": inviati}
    finally:
        if lotto_aperto:
            chiudi_lotto_whatsapp()
