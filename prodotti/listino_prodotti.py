import sys
import os
import json
import csv
import re
import threading
import unicodedata
from core import db
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QScrollArea, QFrame, QMessageBox, QLineEdit, QGridLayout, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, QEvent, Signal
from PySide6.QtGui import QFont, QCursor

from core.style import (
    FONT_FORM, FONT_INPUT, FONT_SERVIZI,
    STYLE_LINE_EDIT, STYLE_BTN_UPLOAD,
)

_INTESTAZIONI_NOME = {
    "nome", "prodotto", "prodotti", "articolo", "titolo", "product", "name", "item",
}
_INTESTAZIONI_DESC = {
    "descrizione", "descrizioni", "desc", "dettaglio", "dettagli", "note",
    "description", "details",
}
_INTESTAZIONI_PREZZO = {
    "prezzo", "prezzi", "euro", "€", "price", "costo", "importo", "listino",
}


def _numero_prezzo(testo):
    """Riconosce un prezzo isolato e lo restituisce come '12,50'. Altrimenti None."""
    t = str(testo or "").strip().lower()
    t = t.replace("€", "").replace("eur", "").replace("euro", "").strip()
    t = t.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d{2}", t):
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,6}([.,]\d{1,2})?", t):
        if "," in t and "." in t:
            return None
        t = t.replace(",", ".")
    else:
        return None
    try:
        valore = float(t)
    except ValueError:
        return None
    if valore < 0 or valore > 100000:
        return None
    return f"{valore:.2f}".replace(".", ",")


def _tipo_intestazione(testo):
    n = " ".join(str(testo or "").strip().lower().split())
    if not n or len(n) > 32:
        return None
    if n in _INTESTAZIONI_PREZZO or n in {"€", "euro"} or any(p in _INTESTAZIONI_PREZZO for p in n.split()):
        return "prezzo"
    if n in _INTESTAZIONI_DESC or n.startswith("desc"):
        return "desc"
    if n in _INTESTAZIONI_NOME or "prodotto" in n or "articolo" in n:
        return "nome"
    return None


def _riga_intestazione(celle):
    tipi = [_tipo_intestazione(c) for c in celle]
    riconosciute = sum(1 for tipo in tipi if tipo)
    if riconosciute == 0 or any(_numero_prezzo(c) for c in celle):
        return None
    if riconosciute < max(1, len(celle) / 2):
        return None
    return tipi


def _prodotto_da_celle(celle):
    celle = [str(c).strip() for c in celle if str(c or "").strip()]
    if not celle:
        return None
    nome, descrizione, prezzo = "", "", ""
    prezzi = [(i, _numero_prezzo(c)) for i, c in enumerate(celle)]
    prezzi = [(i, p) for i, p in prezzi if p]
    if prezzi:
        idx, prezzo = prezzi[-1]
        resto = [c for i, c in enumerate(celle) if i != idx]
    else:
        resto = list(celle)
        idx = -1
    if not resto:
        return None
    if idx == 0:
        nome = resto[-1]
        descrizione = " - ".join(resto[:-1])
    else:
        nome = resto[0]
        descrizione = " - ".join(resto[1:])
    if _tipo_intestazione(nome) and not prezzo:
        return None
    return (nome, prezzo, descrizione)


def _prodotto_da_testo(riga):
    riga = str(riga or "").strip()
    if not riga:
        return None
    pezzi = [p.strip() for p in re.split(r"\s*[|;]\s*|\t+", riga) if p.strip()]
    if len(pezzi) == 1:
        pezzi = [p.strip() for p in re.split(r"\s+[-–—]\s+", riga) if p.strip()]
    if len(pezzi) >= 2:
        return _prodotto_da_celle(pezzi)
    match = re.search(
        r"(?:€\s*)?(\d{1,5}(?:[.,]\d{1,2})?)\s*(?:€|eur|euro)?\s*$",
        riga,
        re.IGNORECASE,
    )
    if not match:
        if _tipo_intestazione(riga):
            return None
        return (riga, "", "")
    prezzo = _numero_prezzo(match.group(1))
    resto = riga[: match.start()].strip(" -–—|:\t")
    if not resto or prezzo is None:
        return (riga, "", "") if not _tipo_intestazione(riga) else None
    parti = [p.strip() for p in re.split(r"\s+[-–—]\s+", resto) if p.strip()]
    nome = parti[0]
    descrizione = " - ".join(parti[1:])
    return (nome, prezzo, descrizione)


def _aggiungi_prodotto(destinazione, visti, prodotto):
    if not prodotto:
        return
    nome, prezzo, descrizione = prodotto
    nome = str(nome or "").strip()
    if not nome or _tipo_intestazione(nome) == "nome" and not prezzo and not descrizione:
        return
    chiave = (nome.casefold(), str(prezzo or ""), str(descrizione or "").casefold())
    if chiave in visti:
        return
    visti.add(chiave)
    destinazione.append((nome, prezzo or "", descrizione or ""))


def _prodotti_da_righe(righe):
    prodotti = []
    visti = set()
    mappa = None
    for raw in righe:
        celle = ["" if c is None else str(c).strip() for c in raw]
        piene = [c for c in celle if c]
        if not piene or all(_tipo_intestazione(c) for c in piene):
            if mappa is None and piene:
                tipi = _riga_intestazione(piene)
                if tipi:
                    indici = [i for i, c in enumerate(celle) if c]
                    mappa = {indici[i]: tipi[i] for i in range(min(len(indici), len(tipi)))}
            continue
        if mappa:
            nome, descrizione, prezzo = "", "", ""
            extra = []
            for i, cella in enumerate(celle):
                if not cella:
                    continue
                tipo = mappa.get(i)
                if tipo == "prezzo":
                    letto = _numero_prezzo(cella)
                    if letto and not prezzo:
                        prezzo = letto
                    elif not letto:
                        extra.append(cella)
                elif tipo == "nome" and not nome:
                    nome = cella
                elif tipo == "desc" and not descrizione:
                    descrizione = cella
                elif not _numero_prezzo(cella):
                    extra.append(cella)
            if not nome and extra:
                nome = extra.pop(0)
            if not descrizione and extra:
                descrizione = " - ".join(extra)
            _aggiungi_prodotto(prodotti, visti, (nome, prezzo, descrizione) if nome else None)
        else:
            _aggiungi_prodotto(prodotti, visti, _prodotto_da_celle(piene))
    return prodotti


def _prodotti_da_linee(linee):
    return _listino_da_righe_libere(linee)


def _normalizza_ricerca(testo):
    testo = unicodedata.normalize("NFD", str(testo or "").casefold())
    testo = "".join(carattere for carattere in testo if unicodedata.category(carattere) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", testo).strip()


def _parole_ricerca(testo):
    return [parola for parola in _normalizza_ricerca(testo).split() if parola]


def _iniziali_in_ordine(iniziali, pezzo):
    posizione = 0
    for lettera in pezzo:
        posizione = iniziali.find(lettera, posizione)
        if posizione < 0:
            return False
        posizione += 1
    return True


def _corrisponde_ricerca(nome, descrizione, query):
    """Prime due lettere del nome, iniziali, oppure dalla seconda lettera."""
    token = _parole_ricerca(query)
    if not token:
        return True
    parole_nome = _parole_ricerca(nome)
    parole = _parole_ricerca(f"{nome or ''} {descrizione or ''}")
    if not parole_nome:
        return False
    iniziali = "".join(parola[0] for parola in parole_nome)
    prime_due = "".join(parola[:2] for parola in parole_nome)
    dalla_seconda = "".join(parola[1] for parola in parole_nome if len(parola) > 1)

    def pezzo_ok(pezzo):
        if any(parola.startswith(pezzo) for parola in parole_nome):
            return True
        if len(pezzo) >= 2 and (
            prime_due.startswith(pezzo)
            or iniziali.startswith(pezzo)
            or _iniziali_in_ordine(dalla_seconda, pezzo)
        ):
            return True
        if len(pezzo) >= 2 and any(len(parola) > 1 and parola[1:].startswith(pezzo) for parola in parole_nome):
            return True
        if len(pezzo) >= 3:
            for parola in parole:
                if parola.startswith(pezzo) or (len(parola) > 1 and parola[1:].startswith(pezzo)):
                    return True
        return False

    return all(pezzo_ok(pezzo) for pezzo in token)


def _punteggio_ricerca(nome, query):
    token = _parole_ricerca(query)
    parole = _parole_ricerca(nome)
    if not token or not parole:
        return 3
    unito = " ".join(token)
    if " ".join(parole).startswith(unito) or parole[0].startswith(unito):
        return 0
    if any(parola.startswith(unito) for parola in parole):
        return 1
    prime_due = "".join(parola[:2] for parola in parole)
    if len(unito) >= 2 and prime_due.startswith(unito):
        return 1
    if any(len(parola) > 1 and parola[1:].startswith(unito) for parola in parole):
        return 2
    return 3


def _leggi_testo(percorso):
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            with open(percorso, "r", encoding=encoding) as handle:
                return handle.read()
        except UnicodeDecodeError:
            continue
    with open(percorso, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


_ETICHETTE_COLONNA = {
    "prodotto": "nome",
    "prodotti": "nome",
    "nome": "nome",
    "articolo": "nome",
    "titolo": "nome",
    "indicazione": "desc",
    "descrizione": "desc",
    "dettaglio": "desc",
    "formato": "formato",
    "quantita": "formato",
    "quantità": "formato",
    "prezzo": "prezzo",
    "prezzi": "prezzo",
    "euro": "prezzo",
    "€": "prezzo",
    "price": "prezzo",
}


def _righe_parole_pdf(parole):
    """Raggruppa le parole del PDF che stanno sulla stessa riga."""
    if not parole:
        return []
    ordinate = sorted(parole, key=lambda parola: (parola["top"], parola["x0"]))
    righe = []
    gruppo = [ordinate[0]]
    top = ordinate[0]["top"]
    for parola in ordinate[1:]:
        if abs(parola["top"] - top) <= 3:
            gruppo.append(parola)
        else:
            righe.append(sorted(gruppo, key=lambda voce: voce["x0"]))
            gruppo = [parola]
            top = parola["top"]
    righe.append(sorted(gruppo, key=lambda voce: voce["x0"]))
    return righe


def _limiti_colonne_pdf(riga):
    etichette = []
    for parola in riga:
        tipo = _ETICHETTE_COLONNA.get(parola["text"].strip().lower().rstrip(".:"))
        if tipo:
            etichette.append((parola["x0"], tipo))
    if not {"nome", "prezzo"}.issubset({tipo for _, tipo in etichette}):
        return None
    etichette.sort()
    limiti = []
    for i, (x, tipo) in enumerate(etichette):
        sinistra = 0 if i == 0 else x - 1
        destra = etichette[i + 1][0] - 1 if i + 1 < len(etichette) else 10**6
        limiti.append((sinistra, destra, tipo))
    return limiti


def _celle_colonne_pdf(riga, limiti):
    testi = {}
    for parola in riga:
        for sinistra, destra, tipo in limiti:
            if sinistra <= parola["x0"] < destra:
                testi.setdefault(tipo, []).append(parola["text"])
                break
    return {tipo: " ".join(parole).strip() for tipo, parole in testi.items()}


def _prodotti_da_colonne_pdf(pagine):
    """Legge un listino PDF dalle colonne reali: nome, descrizione, formato, prezzo."""
    prodotti = []
    visti = set()
    limiti = None
    for pagina in pagine:
        for riga in _righe_parole_pdf(pagina.extract_words() or []):
            nuovi = _limiti_colonne_pdf(riga)
            if nuovi:
                limiti = nuovi
                continue
            if not limiti:
                continue
            celle = _celle_colonne_pdf(riga, limiti)
            nome = celle.get("nome", "").strip()
            descrizione = celle.get("desc", "").strip()
            formato = celle.get("formato", "").strip()
            prezzo = _numero_prezzo(celle.get("prezzo", ""))
            if not nome or not prezzo:
                continue
            if formato:
                descrizione = f"{descrizione} — {formato}" if descrizione else formato
            _aggiungi_prodotto(prodotti, visti, (nome, prezzo, descrizione))
    return prodotti


def _parola_e_prezzo(parola, successiva):
    testo = str(parola.get("text") or "").strip()
    if _numero_prezzo(testo) is None:
        return False
    ha_decimali = "," in testo or "." in testo
    seguito = str((successiva or {}).get("text") or "").strip().lower()
    return ha_decimali or seguito in {"€", "eur", "euro"}


def _colonne_prezzi_pdf(parole):
    """Se i prezzi stanno su due colonne, separa le parole di sinistra e di destra."""
    prezzi = []
    for indice, parola in enumerate(parole):
        successiva = parole[indice + 1] if indice + 1 < len(parole) else None
        if _parola_e_prezzo(parola, successiva):
            prezzi.append(parola)
    if len(prezzi) < 4:
        return [parole]
    prezzi.sort(key=lambda parola: parola["x0"])
    gruppi = [[prezzi[0]]]
    for parola in prezzi[1:]:
        if parola["x0"] - gruppi[-1][-1]["x0"] > 90:
            gruppi.append([parola])
        else:
            gruppi[-1].append(parola)
    if len(gruppi) == 1:
        return [parole]
    bordi = [0]
    for indice in range(1, len(gruppi)):
        fine_sinistra = max(parola["x0"] for parola in gruppi[indice - 1])
        inizio_destra = min(parola["x0"] for parola in gruppi[indice])
        candidati = [
            parola["x0"]
            for parola in parole
            if fine_sinistra + 25 < parola["x0"] < inizio_destra - 5
        ]
        bordi.append((min(candidati) - 2) if candidati else (fine_sinistra + inizio_destra) / 2)
    bordi.append(10**6)
    colonne = [[] for _ in gruppi]
    for parola in parole:
        for indice in range(len(gruppi)):
            if bordi[indice] <= parola["x0"] < bordi[indice + 1]:
                colonne[indice].append(parola)
                break
    return [colonna for colonna in colonne if colonna]


def _prodotti_sulla_riga_pdf(riga):
    trovati = []
    buffer = []
    inizio = None
    for indice, parola in enumerate(riga):
        testo = str(parola.get("text") or "").strip()
        if testo.lower() in {"€", "eur", "euro"}:
            continue
        successiva = riga[indice + 1] if indice + 1 < len(riga) else None
        if _parola_e_prezzo(parola, successiva):
            nome = " ".join(buffer).strip(" -–—·")
            if nome and inizio is not None:
                trovati.append({
                    "nome": nome,
                    "prezzo": _numero_prezzo(testo),
                    "x": inizio,
                    "desc": "",
                })
            buffer = []
            inizio = None
            continue
        if inizio is None:
            inizio = parola["x0"]
        buffer.append(testo)
    return trovati


def _applica_descrizione_pdf(prodotti, riga):
    if not prodotti:
        return
    gruppi = {indice: [] for indice in range(len(prodotti))}
    for parola in riga:
        testo = str(parola.get("text") or "").strip()
        if not testo or testo.lower() in {"€", "eur", "euro"}:
            continue
        indice = 0
        for posizione, prodotto in enumerate(prodotti):
            if parola["x0"] + 6 >= prodotto["x"]:
                indice = posizione
        gruppi[indice].append(testo)
    for indice, prodotto in enumerate(prodotti):
        testo = " ".join(gruppi[indice])
        testo = testo.replace(" · ", " — ").replace("·", "")
        testo = re.sub(r"\s+", " ", testo).strip(" -–—")
        if testo:
            prodotto["desc"] = testo


def _prodotti_da_colonna_prezzi(parole):
    attesa = []
    prodotti = []
    for riga in _righe_parole_pdf(parole):
        sulla_riga = _prodotti_sulla_riga_pdf(riga)
        if sulla_riga:
            prodotti.extend(attesa)
            attesa = sulla_riga
            continue
        if attesa:
            _applica_descrizione_pdf(attesa, riga)
            prodotti.extend(attesa)
            attesa = []
    prodotti.extend(attesa)
    return prodotti


def _prodotti_da_listino_libero(pagine):
    """Listino su una o due colonne: nome e prezzo sulla riga, descrizione sotto."""
    prodotti = []
    visti = set()
    for pagina in pagine:
        parole = sorted(pagina.extract_words() or [], key=lambda parola: (parola["top"], parola["x0"]))
        for colonna in _colonne_prezzi_pdf(parole):
            for prodotto in _prodotti_da_colonna_prezzi(colonna):
                _aggiungi_prodotto(
                    prodotti,
                    visti,
                    (prodotto["nome"], prodotto["prezzo"], prodotto["desc"]),
                )
    return prodotti


def _listino_con_prezzi(prodotti):
    con_prezzo = sum(1 for prodotto in prodotti if prodotto[1])
    return con_prezzo >= 3 and con_prezzo * 2 >= len(prodotti)


def _stesso_prodotto(primo, secondo):
    if (primo[1] or "") != (secondo[1] or ""):
        return False
    nome_a = _normalizza_ricerca(primo[0])
    nome_b = _normalizza_ricerca(secondo[0])
    if not nome_a or not nome_b:
        return False
    if nome_a == nome_b:
        return True
    if len(nome_a) <= len(nome_b):
        corto, nome_corto, nome_lungo = primo, nome_a, nome_b
    else:
        corto, nome_corto, nome_lungo = secondo, nome_b, nome_a
    if not nome_lungo.startswith(nome_corto + " "):
        return False
    coda = nome_lungo[len(nome_corto):].strip()
    descrizione = _normalizza_ricerca(corto[2])
    return bool(coda) and bool(descrizione) and (
        descrizione.startswith(coda) or coda.startswith(descrizione)
    )


def _preferisci_prodotto(primo, secondo):
    if bool(str(primo[2] or "").strip()) != bool(str(secondo[2] or "").strip()):
        return primo if str(primo[2] or "").strip() else secondo
    if len(str(primo[0])) != len(str(secondo[0])):
        return primo if len(str(primo[0])) < len(str(secondo[0])) else secondo
    return primo


_FORMATO_FINALE = re.compile(
    r"(?:\d+(?:[.,]\d+)?\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:ml|cl|l|g|kg)"
    r"|\d+(?:[.,]\d+)?\s*(?:ml|cl|l|g|kg|mg)"
    r"|\d+\s*fiale)\s*$",
    re.IGNORECASE,
)
_PREZZI_NELLA_RIGA = re.compile(
    r"(?:€\s*)?(?P<dec>\d{1,5}[.,]\d{2})\s*(?:€|eur|euro)?"
    r"|(?:€\s*)(?P<intero>\d{1,5})\s*(?:€|eur|euro)",
    re.IGNORECASE,
)


def _nome_e_descrizione(testo):
    testo = str(testo or "").strip(" -–—·|:;,")
    formato = ""
    trovato = _FORMATO_FINALE.search(testo)
    if trovato:
        formato = trovato.group(0).strip()
        testo = testo[: trovato.start()].strip(" -–—·|:,")
    parti = [p.strip() for p in re.split(r"\s+[-–—·]\s+", testo) if p.strip()]
    if len(parti) >= 2:
        nome = parti[0]
        descrizione = " — ".join(parti[1:])
    else:
        spezza = re.match(r"^(.+?)(?=\s+[A-ZÀÈÉÌÒÙ])\s+(.+)$", testo)
        if spezza and len(spezza.group(1).split()) >= 1:
            nome = spezza.group(1).strip()
            descrizione = spezza.group(2).strip()
        else:
            nome, descrizione = testo, ""
    if formato:
        descrizione = f"{descrizione} — {formato}" if descrizione else formato
    return nome.strip(), descrizione.strip()


def _riga_pulita(riga):
    riga = str(riga or "").strip()
    riga = re.sub(r"\.{2,}|…+", " ", riga)
    return re.sub(r"\s+", " ", riga).strip()


def _prezzi_della_riga(riga):
    return list(_PREZZI_NELLA_RIGA.finditer(_riga_pulita(riga)))


def _riga_solo_prezzo(riga):
    riga = _riga_pulita(riga)
    prezzi = _prezzi_della_riga(riga)
    if len(prezzi) != 1:
        return ""
    resto = _PREZZI_NELLA_RIGA.sub(" ", riga)
    resto = re.sub(r"\b(euro|eur)\b", " ", resto, flags=re.IGNORECASE)
    resto = resto.replace("€", " ").strip(" -–—·|:")
    if resto:
        return ""
    match = prezzi[0]
    return _numero_prezzo(match.group("dec") or match.group("intero")) or ""


def _prodotti_nella_riga(riga):
    """Da una riga qualsiasi ricava uno o più prodotti: nome, descrizione, prezzo."""
    riga = _riga_pulita(riga)
    if not riga or riga.lower().startswith("note"):
        return []
    pezzi = [p.strip() for p in re.split(r"\t+|\s*[|;]\s*", riga) if p.strip()]
    if len(pezzi) >= 2 and sum(1 for p in pezzi if _numero_prezzo(p)) == 1:
        prodotto = _prodotto_da_celle(pezzi)
        if prodotto and prodotto[0] and len(prodotto[0]) <= 90:
            return [prodotto]
    trovati = []
    precedenti = 0
    corrispondenze = _prezzi_della_riga(riga)
    if not corrispondenze:
        return []
    for indice, match in enumerate(corrispondenze):
        prima = riga[precedenti:match.start()].strip(" -–—·|:\t")
        fine_dopo = corrispondenze[indice + 1].start() if indice + 1 < len(corrispondenze) else len(riga)
        dopo = riga[match.end():fine_dopo].strip(" -–—·|:\t")
        if prima:
            pezzo = prima
            precedenti = match.end()
        else:
            pezzo = dopo
            precedenti = fine_dopo
        prezzo = _numero_prezzo(match.group("dec") or match.group("intero"))
        if not pezzo or not prezzo:
            continue
        nome, descrizione = _nome_e_descrizione(pezzo)
        if not nome or len(nome) > 90 or nome.lower().startswith("note"):
            continue
        if _tipo_intestazione(nome) and not descrizione:
            continue
        trovati.append((nome, prezzo, descrizione))
    return trovati


def _riga_e_descrizione(linee, indice):
    """La riga descrive il prodotto precedente, non è il nome di un prodotto che arriva dopo."""
    if indice >= len(linee) or _prezzi_della_riga(linee[indice]) or linee[indice].isupper():
        return False
    if len(linee[indice]) > 90:
        return False
    cursore = indice
    while cursore < len(linee) and not _prezzi_della_riga(linee[cursore]):
        cursore += 1
    if cursore < len(linee) and _riga_solo_prezzo(linee[cursore]):
        return False
    return True


def _listino_da_righe_libere(linee):
    """Unisce nome, descrizione e prezzo anche se stanno su righe diverse."""
    linee = [_riga_pulita(riga) for riga in linee]
    linee = [riga for riga in linee if riga and not riga.lower().startswith("note")]
    prodotti = []
    visti = set()
    indice = 0
    while indice < len(linee):
        riga = linee[indice]
        prezzo_isolato = _riga_solo_prezzo(riga)
        ricavati = [] if prezzo_isolato else _prodotti_nella_riga(riga)
        if ricavati:
            for prodotto in ricavati:
                _aggiungi_prodotto(prodotti, visti, prodotto)
            indice += 1
            if prodotti and prodotti[-1][1] and not prodotti[-1][2] and _riga_e_descrizione(linee, indice):
                nome, prezzo, _descrizione = prodotti[-1]
                prodotti[-1] = (nome, prezzo, linee[indice])
                indice += 1
            continue
        if prezzo_isolato and indice + 1 < len(linee) and not _prezzi_della_riga(linee[indice + 1]):
            nome, descrizione = _nome_e_descrizione(linee[indice + 1])
            passo = 2
            if (
                indice + 2 < len(linee)
                and not _prezzi_della_riga(linee[indice + 2])
                and not linee[indice + 2].isupper()
                and len(linee[indice + 2]) <= 90
            ):
                descrizione = f"{descrizione} — {linee[indice + 2]}" if descrizione else linee[indice + 2]
                passo = 3
            if nome and not nome.isupper() and len(nome) <= 90:
                _aggiungi_prodotto(prodotti, visti, (nome, prezzo_isolato, descrizione))
            indice += passo
            continue
        if prezzo_isolato:
            indice += 1
            continue
        blocco = [riga]
        cursore = indice + 1
        while cursore < len(linee) and not _prezzi_della_riga(linee[cursore]):
            blocco.append(linee[cursore])
            cursore += 1
        if cursore < len(linee) and _riga_solo_prezzo(linee[cursore]):
            nome, descrizione = _nome_e_descrizione(blocco[0])
            resto = " — ".join(blocco[1:])
            if resto:
                descrizione = f"{descrizione} — {resto}" if descrizione else resto
            if nome and not nome.isupper() and len(nome) <= 90:
                _aggiungi_prodotto(prodotti, visti, (nome, _riga_solo_prezzo(linee[cursore]), descrizione))
            indice = cursore + 1
            continue
        indice += 1
    return prodotti


def _bande_orizzontali(parole, spazio):
    """Spezza la pagina in colonne dove c'è un vuoto orizzontale."""
    if not parole:
        return []
    intervalli = sorted(
        (float(parola["x0"]), float(parola.get("x1", parola["x0"])))
        for parola in parole
    )
    unite = [list(intervalli[0])]
    for x0, x1 in intervalli[1:]:
        if x0 - unite[-1][1] <= spazio:
            unite[-1][1] = max(unite[-1][1], x1)
        else:
            unite.append([x0, x1])
    return unite


def _testo_delle_parole(parole):
    return [
        " ".join(str(parola.get("text") or "").strip() for parola in riga if str(parola.get("text") or "").strip())
        for riga in _righe_parole_pdf(parole)
    ]


def _prodotti_da_impaginazione(pagine):
    """Prova più larghezze di colonna e tiene l'impaginazione che rende più prodotti veri."""
    migliore = []
    migliore_qualita = -1
    for spazio in (6, 12, 18, 28, 40, 70, 120, 10**6):
        prodotti = []
        visti = set()
        for pagina in pagine:
            parole = pagina.extract_words() or []
            for inizio, fine in _bande_orizzontali(parole, spazio):
                colonna = [
                    parola for parola in parole
                    if inizio - 1 <= float(parola["x0"]) <= fine + 1
                ]
                for prodotto in _listino_da_righe_libere(_testo_delle_parole(colonna)):
                    _aggiungi_prodotto(prodotti, visti, prodotto)
        qualita = _qualita_listino(prodotti)
        if qualita > migliore_qualita:
            migliore_qualita = qualita
            migliore = prodotti
    return migliore


def _qualita_listino(prodotti):
    if not prodotti:
        return -1
    punti = 0
    for nome, prezzo, descrizione in prodotti:
        nome = str(nome or "").strip()
        if not nome or nome.lower().startswith("note") or len(nome) > 100:
            punti -= 1
            continue
        if not prezzo:
            punti -= 0.4
            continue
        punti += 0.45 if len(nome) > 55 else 1
        if str(descrizione or "").strip():
            punti += 0.35
    return punti


def _scegli_listino(candidati):
    """Tra tutte le letture possibili tiene quella che sembra un listino vero."""
    letture = [list(candidata) for candidata in candidati if candidata]
    if not letture:
        return []
    letture.sort(key=_qualita_listino, reverse=True)
    migliore = letture[0]
    for altra in letture[1:3]:
        unita = _unisci_prodotti(migliore, altra)
        if _qualita_listino(unita) >= _qualita_listino(migliore) + 1.5:
            migliore = unita
    return _pulisci_listino(migliore)


def _pulisci_listino(prodotti):
    puliti = []
    for nome, prezzo, descrizione in prodotti:
        nome = str(nome or "").strip()
        if not nome or len(nome) > 100 or nome.lower().startswith("note"):
            continue
        puliti.append((nome, prezzo or "", descrizione or ""))
    con_prezzo = sum(1 for prodotto in puliti if prodotto[1])
    if con_prezzo >= 3 and con_prezzo * 2 >= len(puliti):
        puliti = [prodotto for prodotto in puliti if prodotto[1]]
    return puliti


def _unisci_prodotti(prima, seconda):
    """Tiene i prodotti letti da tutti e due i modi, senza doppioni."""
    uniti = []
    for prodotto in list(prima or []) + list(seconda or []):
        nome = str(prodotto[0] or "").strip()
        if not nome:
            continue
        voce = (nome, prodotto[1] or "", prodotto[2] or "")
        indice = next((i for i, esistente in enumerate(uniti) if _stesso_prodotto(esistente, voce)), None)
        if indice is None:
            uniti.append(voce)
        else:
            uniti[indice] = _preferisci_prodotto(uniti[indice], voce)
    return uniti


class _ScrollGriglia(QScrollArea):
    """La griglia resta alta quanto le card: niente spazio vuoto da scorrere in fondo."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.adatta_contenuto()

    def adatta_contenuto(self):
        if getattr(self, "_adatta", False):
            return
        widget = self.widget()
        if widget is None:
            return
        layout = widget.layout()
        larghezza = self.viewport().width()
        if layout is None or larghezza <= 0 or layout.count() == 0:
            return
        self._adatta = True
        try:
            widget.setMinimumSize(0, 0)
            widget.setMaximumSize(16777215, 16777215)
            widget.resize(larghezza, max(widget.height(), 1))
            layout.invalidate()
            altezza = layout.minimumSize().height()
            if altezza <= 0:
                return
            widget.setFixedSize(larghezza, altezza)
            layout.activate()
        finally:
            self._adatta = False


class ProductCard(QFrame):
    def __init__(self, titolo, prezzo, descrizione=""):
        super().__init__()
        self.setObjectName("ProductCard")

        self.setStyleSheet("""
            QFrame#ProductCard {
                background-color: #FFFFFF;
                border: 1px solid #E4DCCB;
                border-radius: 12px;
            }
            QFrame#ProductCard:hover {
                border: 1px solid #B08D3E;
                background-color: #FFFDF8;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(16)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        info_layout.setContentsMargins(0, 0, 0, 0)

        font_titolo = QFont(FONT_FORM)
        font_titolo.setBold(True)

        lbl_titolo = QLabel(titolo)
        lbl_titolo.setFont(font_titolo)
        lbl_titolo.setStyleSheet("color: #26221C; border: none; background: transparent;")
        info_layout.addWidget(lbl_titolo)

        if descrizione and descrizione.strip() and descrizione != titolo:
            lbl_desc = QLabel(descrizione)
            lbl_desc.setFont(FONT_SERVIZI)
            lbl_desc.setStyleSheet("color: #8A7F6D; border: none; background: transparent;")
            lbl_desc.setWordWrap(True)
            info_layout.addWidget(lbl_desc)

        layout.addLayout(info_layout, stretch=5)

        prezzo_str = f"€ {prezzo}" if prezzo and prezzo != "0" else "N/D"

        font_prezzo = QFont(FONT_FORM)
        font_prezzo.setBold(True)

        lbl_prezzo = QLabel(prezzo_str)
        lbl_prezzo.setAlignment(Qt.AlignCenter)
        lbl_prezzo.setFont(font_prezzo)
        lbl_prezzo.setStyleSheet("""
            color: #8F6F2C;
            background-color: #F5EBD8;
            border-radius: 6px;
            padding: 8px 14px;
            border: 1px solid #E4DCCB;
        """)
        layout.addWidget(lbl_prezzo, stretch=1)


class ListinoProdottiApp(QWidget):
    _dati_pronti = Signal(int, object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tutti_i_prodotti = []
        self._trascinamento_attivo = False
        self._filtro_attivo = False
        self._versione_listino = 0
        self._dati_pronti.connect(self._applica_listino_db)
        self.init_ui()
        self.setAcceptDrops(True)
        self.carica_da_database()

    def showEvent(self, event):
        super().showEvent(event)
        applicazione = QApplication.instance()
        if applicazione is not None and not self._filtro_attivo:
            applicazione.installEventFilter(self)
            self._filtro_attivo = True

    def hideEvent(self, event):
        applicazione = QApplication.instance()
        if applicazione is not None and self._filtro_attivo:
            applicazione.removeEventFilter(self)
            self._filtro_attivo = False
        super().hideEvent(event)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 32, 32, 32)
        main_layout.setSpacing(20)

        actions_layout = QVBoxLayout()
        actions_layout.setSpacing(12)

        self.btn_upload = QPushButton("📂 Seleziona e Carica Listino")
        self.btn_upload.setStyleSheet(STYLE_BTN_UPLOAD)
        self.btn_upload.setFont(FONT_FORM)
        self.btn_upload.setCursor(Qt.PointingHandCursor)
        self.btn_upload.clicked.connect(self.carica_file)
        actions_layout.addWidget(self.btn_upload)

        # --- BARRA DI RICERCA ORIZZONTALE (Stile Cartella Cliente) ---
        search_layout = QHBoxLayout()
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(6)

        lbl_cerca = QLabel("🔍 Cerca:")
        if FONT_INPUT:
            lbl_cerca.setFont(FONT_INPUT)
        search_layout.addWidget(lbl_cerca)

        self.search_box = QLineEdit()
        self.search_box.setStyleSheet(STYLE_LINE_EDIT)
        self.search_box.setFont(FONT_INPUT)
        self.search_box.setPlaceholderText("Cerca...")
        self.search_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search_box.textChanged.connect(self.filtra_prodotti)
        self.search_box.setEnabled(False)
        search_layout.addWidget(self.search_box)

        actions_layout.addLayout(search_layout)

        main_layout.addLayout(actions_layout)

        self._stile_scroll = """
            QScrollArea { border: none; background: transparent; }
        """
        self.scroll_area = _ScrollGriglia()
        self.scroll_area.setWidgetResizable(False)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet(self._stile_scroll)
        self.scroll_area.setAcceptDrops(True)
        self.scroll_area.viewport().setAcceptDrops(True)

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.scroll_content.setAcceptDrops(True)

        self.cards_layout = QGridLayout(self.scroll_content)
        self.cards_layout.setSpacing(16)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setAlignment(Qt.AlignTop)

        self.mostra_stato_vuoto(
            "Nessun file caricato",
            "Clicca sul pulsante sopra oppure trascina qui il file del listino",
        )

        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)

    def get_db_connection(self):
        return db.get_db_connection()

    def carica_da_database(self):
        """La scheda si apre subito: i prodotti arrivano quando il database risponde."""
        self._versione_listino += 1
        versione = self._versione_listino

        def lavoro():
            prodotti = None
            errore = None
            try:
                connessione = self.get_db_connection()
                cursor = connessione.cursor()
                if not db.tabella_esiste(cursor, "listino"):
                    db.crea_tabella_listino(cursor)
                    connessione.commit()
                cursor.execute("SELECT titolo, prezzo, descrizione FROM `listino`;")
                risultati = cursor.fetchall()
                cursor.close()
                connessione.close()
                prodotti = [(r[0], r[1], r[2]) for r in risultati]
            except Exception as e:
                errore = str(e)
            self._dati_pronti.emit(versione, prodotti, errore)

        threading.Thread(target=lavoro, daemon=True).start()

    def _applica_listino_db(self, versione, prodotti, errore):
        if versione != self._versione_listino:
            return
        if errore:
            print(f"Nota: Impossibile caricare dal database all'avvio ({errore})")
            return
        if not prodotti:
            return
        self.tutti_i_prodotti = prodotti
        self.search_box.setEnabled(True)
        self.aggiorna_lista_card(self.tutti_i_prodotti)

    def salva_su_db_con_sovrascrittura(self, prodotti):
        table_name = "listino"
        try:
            connessione = self.get_db_connection()
            cursor = connessione.cursor()
            if db.tabella_esiste(cursor, table_name):
                cursor.execute(f"TRUNCATE TABLE `{table_name}`;")
            else:
                db.crea_tabella_listino(cursor)
            sql_insert = f"INSERT INTO `{table_name}` (titolo, prezzo, descrizione) VALUES (%s, %s, %s)"
            cursor.executemany(sql_insert, prodotti)
            connessione.commit()
            cursor.close()
            connessione.close()
            return True
        except Exception as e:
            QMessageBox.critical(self, "Errore Database", f"Errore durante il salvataggio su MySQL:\n{str(e)}")
            return False

    def mostra_stato_vuoto(self, titolo_testo, sottotitolo_testo):
        self.pulisci_layout_card()

        self.empty_container = QWidget()
        empty_layout = QVBoxLayout(self.empty_container)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)

        lbl_empty_icon = QLabel("📊")
        lbl_empty_icon.setStyleSheet("font-size: 36px; border: none;")
        lbl_empty_icon.setAlignment(Qt.AlignCenter)

        lbl_empty_text = QLabel(titolo_testo)
        lbl_empty_text.setFont(FONT_FORM)
        lbl_empty_text.setStyleSheet("color: #3F382E; border: none;")
        lbl_empty_text.setAlignment(Qt.AlignCenter)

        lbl_empty_sub = QLabel(sottotitolo_testo)
        lbl_empty_sub.setFont(FONT_SERVIZI)
        lbl_empty_sub.setStyleSheet("color: #8A7F6D; border: none;")
        lbl_empty_sub.setAlignment(Qt.AlignCenter)

        empty_layout.addWidget(lbl_empty_icon)
        empty_layout.addWidget(lbl_empty_text)
        empty_layout.addWidget(lbl_empty_sub)

        self.cards_layout.addWidget(self.empty_container, 0, 0)

    def pulisci_layout_card(self):
        while self.cards_layout.count() > 0:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for riga in range(self.cards_layout.rowCount()):
            self.cards_layout.setRowStretch(riga, 0)
            self.cards_layout.setRowMinimumHeight(riga, 0)

    def eventFilter(self, obj, event):
        tipo = event.type()
        if tipo not in (
            QEvent.Type.DragEnter,
            QEvent.Type.DragMove,
            QEvent.Type.DragLeave,
            QEvent.Type.Drop,
        ):
            return False
        if not self._widget_nel_listino(obj):
            return False
        if tipo == QEvent.Type.DragLeave:
            if not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
                self._evidenzia_trascinamento(False)
            return False
        percorsi = self._file_dal_trascinamento(event)
        if not percorsi:
            return False
        event.acceptProposedAction()
        self._evidenzia_trascinamento(tipo != QEvent.Type.Drop)
        if tipo == QEvent.Type.Drop:
            self.importa_percorso(percorsi[0])
        return True

    def _widget_nel_listino(self, obj):
        widget = obj
        while widget is not None:
            if widget is self:
                return True
            widget = widget.parent() if hasattr(widget, "parent") else None
        return False

    def _file_dal_trascinamento(self, event):
        mime = event.mimeData() if hasattr(event, "mimeData") else None
        if mime is None or not mime.hasUrls():
            return []
        percorsi = []
        for url in mime.urls():
            percorso = url.toLocalFile()
            if percorso and os.path.isfile(percorso):
                percorsi.append(percorso)
        return percorsi

    def _evidenzia_trascinamento(self, attivo):
        if attivo == self._trascinamento_attivo:
            return
        self._trascinamento_attivo = attivo
        if attivo:
            self.scroll_area.setStyleSheet(
                self._stile_scroll
                + "QScrollArea { border: 2px dashed #B08D3E; border-radius: 12px; background: #FFFDF8; }"
            )
        else:
            self.scroll_area.setStyleSheet(self._stile_scroll)

    def carica_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Apri file listino", "",
            "Tutti i file (*.*)"
        )
        if file_name:
            self.importa_percorso(file_name)

    def importa_percorso(self, file_name):
        self._versione_listino += 1
        try:
            prodotti = self.estrai_solo_da_tabelle(file_name)
            if not prodotti:
                QMessageBox.warning(self, "Attenzione", "Nessun prodotto trovato nel file.")
                return

            if not self.salva_su_db_con_sovrascrittura(prodotti):
                return
            self.tutti_i_prodotti = prodotti
            self.search_box.setEnabled(True)
            self.search_box.clear()
            self.aggiorna_lista_card(self.tutti_i_prodotti)

        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Errore durante l'elaborazione:\n{str(e)}")

    def filtra_prodotti(self, testo_ricerca):
        testo_ricerca = str(testo_ricerca or "").strip()
        if not testo_ricerca:
            self.aggiorna_lista_card(self.tutti_i_prodotti)
            return

        filtrati = [
            p for p in self.tutti_i_prodotti
            if _corrisponde_ricerca(p[0], p[2], testo_ricerca)
        ]
        filtrati.sort(key=lambda p: (_punteggio_ricerca(p[0], testo_ricerca), str(p[0]).casefold()))
        if not filtrati:
            self.mostra_stato_vuoto("Nessun risultato trovato", f"Nessun prodotto corrisponde a \"{testo_ricerca}\"")
        else:
            self.aggiorna_lista_card(filtrati)

    def estrai_solo_da_tabelle(self, file_path):
        """Prova ogni struttura possibile e tiene il listino più coerente."""
        ext = os.path.splitext(file_path)[1].lower()
        firma = b""
        try:
            with open(file_path, "rb") as handle:
                firma = handle.read(8)
        except OSError:
            firma = b""
        candidati = []
        if ext == ".pdf" or firma.startswith(b"%PDF"):
            candidati.extend(self._candidati_pdf(file_path))
        if ext in (".xlsx", ".xlsm") or firma.startswith(b"PK"):
            candidati.append(self._prodotti_excel(file_path))
        if ext == ".docx" or firma.startswith(b"PK"):
            candidati.append(self._prodotti_word(file_path))
        if ext == ".json" or firma[:1] in (b"{", b"["):
            candidati.append(self._prodotti_json(file_path))
        if ext in (".csv", ".tsv", ".txt", ".text", ".html", ".htm", ".md", "") or not firma.startswith((b"%PDF", b"PK")):
            try:
                candidati.append(self._prodotti_testo(_leggi_testo(file_path), ext))
            except Exception:
                pass
        scelto = _scegli_listino(candidati)
        if scelto:
            return scelto
        raise ValueError(
            "In questo file non ho trovato prodotti con un nome e un prezzo. "
            "Va bene un PDF, Excel, Word, CSV, JSON o un testo, anche se le colonne sono in ordine diverso."
        )

    def _prodotti_excel(self, file_path):
        import openpyxl
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
        except Exception:
            return []
        righe = []
        linee = []
        for sheet in wb.worksheets:
            for row in sheet.iter_rows(values_only=True):
                valori = [c for c in row if c is not None and str(c).strip()]
                if not valori:
                    continue
                righe.append(valori)
                linee.append(" | ".join(str(c).strip() for c in valori))
        return _scegli_listino([_prodotti_da_righe(righe), _prodotti_da_linee(linee)])

    def _prodotti_word(self, file_path):
        import docx
        try:
            doc = docx.Document(file_path)
        except Exception:
            return []
        righe = []
        for table in doc.tables:
            for row in table.rows:
                valori = []
                visti = set()
                for cell in row.cells:
                    testo = cell.text.strip()
                    if testo and testo not in visti:
                        visti.add(testo)
                        valori.append(testo)
                if valori:
                    righe.append(valori)
        return _scegli_listino([
            _prodotti_da_righe(righe),
            _prodotti_da_linee(p.text.strip() for p in doc.paragraphs if p.text.strip()),
        ])

    def _candidati_pdf(self, file_path):
        import pdfplumber
        candidati = []
        try:
            with pdfplumber.open(file_path) as pdf:
                candidati.append(_prodotti_da_colonne_pdf(pdf.pages))
                candidati.append(_prodotti_da_listino_libero(pdf.pages))
                candidati.append(_prodotti_da_impaginazione(pdf.pages))
                righe = []
                linee = []
                for page in pdf.pages:
                    for tabella in page.extract_tables() or []:
                        for row in tabella:
                            valori = [cell for cell in row if cell is not None and str(cell).strip()]
                            if valori:
                                righe.append(valori)
                    testo = page.extract_text() or ""
                    linee.extend(riga.strip() for riga in testo.splitlines() if riga.strip())
                candidati.append(_prodotti_da_righe(righe))
                candidati.append(_prodotti_da_linee(linee))
        except Exception:
            return []
        return candidati

    def _prodotti_json(self, file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                content = json.load(handle)
        except Exception:
            return []
        if isinstance(content, dict):
            content = content.get("prodotti") or content.get("items") or content.get("products") or [content]
        if not isinstance(content, list):
            return []
        prodotti = []
        visti = set()
        for item in content:
            if isinstance(item, dict):
                nome = ""
                descrizione = ""
                prezzo = ""
                for chiave, valore in item.items():
                    tipo = _tipo_intestazione(chiave)
                    testo = str(valore or "").strip()
                    if not testo:
                        continue
                    if tipo == "nome" and not nome:
                        nome = testo
                    elif tipo == "desc" and not descrizione:
                        descrizione = testo
                    elif tipo == "prezzo" and not prezzo:
                        prezzo = _numero_prezzo(testo) or testo
                if not nome:
                    nome = next((str(v).strip() for v in item.values() if str(v or "").strip() and not _numero_prezzo(v)), "")
                _aggiungi_prodotto(prodotti, visti, (nome, prezzo, descrizione) if nome else None)
            elif isinstance(item, (list, tuple)):
                _aggiungi_prodotto(prodotti, visti, _prodotto_da_celle(item))
            else:
                _aggiungi_prodotto(prodotti, visti, _prodotto_da_testo(item))
        return prodotti

    def _prodotti_testo(self, testo, ext):
        if ext in (".html", ".htm"):
            testo = re.sub(r"<[^>]+>", "\n", testo)
        if ext == ".json":
            return []
        campione = testo[:4096]
        try:
            dialect = csv.Sniffer().sniff(campione, delimiters=",;\t|")
        except csv.Error:
            dialect = None
        da_csv = []
        if dialect is not None and ext in (".csv", ".tsv"):
            righe = []
            for row in csv.reader(testo.splitlines(), dialect):
                valori = [c.strip() for c in row if c.strip()]
                if valori:
                    righe.append(valori)
            da_csv = _prodotti_da_righe(righe)
        da_linee = _prodotti_da_linee(riga.strip() for riga in testo.splitlines() if riga.strip())
        return _scegli_listino([da_csv, da_linee])

    # -----------------------------
    # GRIGLIA NON RESPONSIVE (3 COLONNE FISSE)
    # -----------------------------
    def aggiorna_lista_card(self, prodotti):
        self.pulisci_layout_card()

        if not prodotti:
            return

        num_colonne = 3  # FISSO

        for index, (titolo, prezzo, desc) in enumerate(prodotti):
            card = ProductCard(titolo, prezzo, desc)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

            row = index // num_colonne
            col = index % num_colonne

            self.cards_layout.addWidget(card, row, col, 1, 1, Qt.AlignTop)

        for col_idx in range(num_colonne):
            self.cards_layout.setColumnStretch(col_idx, 1)

        QTimer.singleShot(0, self.scroll_area.adatta_contenuto)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ListinoProdottiApp()
    window.setWindowTitle("Listino prodotti 10.5")
    window.resize(1050, 750)
    window.show()
    sys.exit(app.exec())
