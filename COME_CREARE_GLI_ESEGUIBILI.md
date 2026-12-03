# Come creare il programma per Windows

Il programma è `main.py`. L'eseguibile si crea con PyInstaller su questo PC.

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

Si copia tutta la cartella `10.5 Mario Ammirati`, non solo il `.exe`. Dentro c'è la cartella `_internal` con Qt e le librerie.

Serve MySQL acceso sul PC e il file `.env` accanto all'eseguibile.

Su GitHub, il workflow `.github/workflows/build-windows.yml` produce lo stesso ZIP nella release `app-windows`.

## Se qualcosa non funziona

| Sintomo | Causa |
| --- | --- |
| "Impossibile preparare il database" | MySQL spento, password sbagliata nel `.env`, oppure `.env` mancante |
| WhatsApp chiede di nuovo il QR | La sessione non viene copiata nel pacchetto: è normale al primo avvio |
