@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==================================================
echo   10.5 Mario Ammirati - costruzione per Windows
echo ==================================================
echo.

set "PY=venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Creo l'ambiente Python in venv...
    python -m venv venv
    if errorlevel 1 (
        echo.
        echo Manca Python 3. Installalo da python.org e rilancia questo file.
        goto :errore
    )
)

echo Aggiorno pip e le librerie...
"%PY%" -m pip install --upgrade pip --quiet
"%PY%" -m pip install -r requirements.txt pyinstaller --quiet
if errorlevel 1 goto :errore

echo Creo l'icona .ico dall'immagine...
"%PY%" -c "from PIL import Image; Image.open('image/logo_10.5.png').save('image/logo_10.5.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
if errorlevel 1 goto :errore

echo.
echo Costruisco l'eseguibile (puo' richiedere alcuni minuti)...
echo.

"%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir ^
    --name "10.5 Mario Ammirati" ^
    --icon "image\logo_10.5.ico" ^
    --add-data "image;image" ^
    --collect-all PySide6 ^
    --collect-submodules mysql.connector ^
    --collect-submodules pdfplumber ^
    --collect-submodules docx ^
    --collect-submodules openpyxl ^
    --hidden-import dotenv ^
    --collect-all playwright ^
    --collect-all comtypes ^
    main.py
if errorlevel 1 goto :errore

if exist ".env" (
    copy /Y ".env" "dist\10.5 Mario Ammirati\.env" >nul
    echo File .env copiato accanto all'eseguibile.
) else (
    echo ATTENZIONE: manca il file .env in questa cartella.
    echo Copia .env.example in .env, compila i dati di MySQL e mettilo accanto all'eseguibile.
)

if exist "dist\10.5_Mario_Ammirati_Windows.zip" del /Q "dist\10.5_Mario_Ammirati_Windows.zip" >nul
set "ZIP=dist\10.5_Mario_Ammirati_Windows.zip"
for /L %%i in (1,1,5) do (
    if not exist "%ZIP%" (
        powershell -NoProfile -Command "Compress-Archive -Path 'dist\10.5 Mario Ammirati\*' -DestinationPath '%ZIP%' -Force -ErrorAction Stop" >nul 2>&1
        if errorlevel 1 timeout /t 3 /nobreak >nul
    )
)
if not exist "%ZIP%" (
    echo.
    echo Non sono riuscito a creare lo ZIP: un altro programma sta usando i file.
    echo Chiudi l'antivirus o riprova, oppure copia a mano la cartella "dist\10.5 Mario Ammirati".
    goto :errore
)

echo.
echo ==================================================
echo   Fatto.
echo   Programma: dist\10.5 Mario Ammirati\10.5 Mario Ammirati.exe
echo   Da copiare: dist\10.5_Mario_Ammirati_Windows.zip
echo ==================================================
if not defined CI (
    start "" "dist"
    pause
)
exit /b 0

:errore
echo.
echo Costruzione non riuscita. Leggi le righe di errore qui sopra.
if not defined CI pause
exit /b 1
