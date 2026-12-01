# Come creare i due programmi (Windows e Mac)

Il programma è lo stesso: `main.py`. Cambia solo il "contenitore" che si crea
con PyInstaller. **PyInstaller non può creare un programma per Mac da Windows**:
compila solo per il sistema su cui gira. Per questo il Mac si costruisce o su un
Mac vero, oppure su GitHub (che ha Mac veri in cloud, gratis per i repository
pubblici).

---

## 1. Windows — si fa qui sul PC

Doppio clic su **`costruisci_windows.bat`**.

Lo script:
1. usa la cartella `venv` (la crea se manca);
2. installa `requirements.txt` + PyInstaller;
3. crea l'icona `image/logo_10.5.ico` dall'immagine PNG;
4. costruisce il programma;
5. copia il `.env` accanto all'eseguibile;
6. prepara lo ZIP da copiare.

Risultato:

```
dist\10.5 Mario Ammirati\10.5 Mario Ammirati.exe   <- il programma
dist\10.5_Mario_Ammirati_Windows.zip               <- da copiare/spostare
```

**Attenzione:** si copia tutta la cartella `10.5 Mario Ammirati`, non solo il
`.exe`. Dentro c'è la cartella `_internal` con Qt e le librerie.

Serve MySQL acceso sul PC e il file `.env` accanto all'eseguibile
(vedi `.env.example`).

---

## 2. Mac — non si può fare da Windows

Ci sono due strade.

### A) GitHub Actions (consigliata: non serve un Mac sotto mano)

Il repository è già collegato a GitHub (`Jacopo2125/10.5`) e ci sono due
workflow:

| File | Cosa produce |
| --- | --- |
| `.github/workflows/build-mac.yml` | `10.5_Mario_Ammirati_AppleSilicon.dmg` (Mac con chip M1/M2/M3/M4) |
| `.github/workflows/build-windows.yml` | `10.5_Mario_Ammirati_Windows.zip` |

Procedura:

1. Da questa cartella:
   ```bat
   git add .
   git commit -m "Costruzione Windows e Mac"
   git push
   ```
2. Su GitHub → scheda **Actions** → partono "Build macOS App" e
   "Build Windows App" (si possono anche avviare a mano con *Run workflow*).
3. Quando sono verdi, i file sono pronti in **Releases**:
   - `app-macos` → `10.5_Mario_Ammirati_AppleSilicon.dmg`
   - `app-windows` → `10.5_Mario_Ammirati_Windows.zip`
4. Scarica il `.dmg` e copialo sul Mac.

Se in futuro il Mac fosse Intel, basta cambiare una riga in
`.github/workflows/build-mac.yml`: `runs-on: macos-latest` →
`runs-on: macos-15-intel`.

La prima volta il file `.dmg` va aperto e l'app trascinata in *Applicazioni*.
L'app non è firmata con un certificato Apple: al primo avvio tasto destro
sull'icona → **Apri** → **Apri**.

### B) Direttamente sul Mac

Copia tutta la cartella del progetto sul Mac, apri il Terminale e:

```bash
cd /percorso/10.5_marioammirati
bash costruisci_mac.sh
```

Serve Python 3 installato (python.org). Alla fine trovi
`dist/10.5_Mario_Ammirati.dmg` e `dist/10.5 Mario Ammirati.app`.
Lo script richiede macOS 12 o superiore.

---

## 3. Cosa serve sul Mac perché il programma funzioni

1. **MySQL** installato e acceso.
2. Il file **`.env`** nella stessa cartella che contiene
   `10.5 Mario Ammirati.app` (non dentro l'app). Copia `.env.example`,
   rinominalo `.env` e metti la password vera di MySQL:

   ```
   HOST=127.0.0.1
   USER=root
   PASSWORD_ROOT=la_password_di_mysql_del_mac
   DATABASE=db_10.5
   SECRET_KEY=una_chiave_a_caso
   ```

3. Al primo avvio il programma crea da solo il database `db_10.5` e tutte le
   tabelle. Se MySQL non è acceso compare:
   *"Impossibile preparare il database. Verifica che MySQL sia acceso."*

Il database resta **locale a quel computer**: il Mac usa il suo MySQL, il PC
Windows usa il suo. Non si sincronizzano tra loro.

---

## 4. Se qualcosa non funziona

| Sintomo | Causa |
| --- | --- |
| "Impossibile preparare il database" | MySQL spento, password sbagliata nel `.env`, oppure `.env` mancante |
| L'app non si apre sul Mac ("danneggiata" / "sviluppatore non identificato") | Non è firmata: tasto destro → Apri, oppure *Impostazioni → Privacy e sicurezza → Apri comunque* |
| "Bad CPU type in executable" | DMG sbagliato: Intel su Mac Apple Silicon o viceversa |
| WhatsApp chiede di nuovo il QR | La sessione del browser non viene copiata nel pacchetto: è normale al primo avvio |
