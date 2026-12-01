#!/bin/bash
# Crea «10.5 Mario Ammirati.app». Va eseguito su un Mac, non su Windows.
set -euo pipefail

cd "$(dirname "$0")"

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "Questo eseguibile si costruisce solo su un Mac."
    exit 1
fi

versione="$(sw_vers -productVersion 2>/dev/null || echo 0)"
maggiore="${versione%%.*}"
if [[ "$maggiore" -lt 12 ]]; then
    echo "Questo Mac è $versione. L'agenda, con le finestre di questa versione, parte da macOS 12."
    exit 1
fi

interprete="${PYTHON:-}"
if [[ -z "$interprete" ]]; then
    for candidato in python3.14 python3.13 python3.12 python3; do
        if command -v "$candidato" >/dev/null 2>&1; then
            interprete="$candidato"
            break
        fi
    done
fi
if [[ -z "$interprete" ]]; then
    echo "Manca Python 3. Si installa da python.org, poi si rilancia questo script."
    exit 1
fi

echo "Uso $($interprete --version)"
"$interprete" -m venv .venv-mac
# shellcheck disable=SC1091
source .venv-mac/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
# Il browser di Playwright non entra nell'app: la firma di macOS lo rifiuta.
# WhatsApp Desktop resta la via principale. Il Web usa Chrome o Edge del Mac.

python -m PyInstaller --noconfirm --clean --windowed --onedir \
    --name "10.5 Mario Ammirati" \
    --icon "image/logo_10.5.icns" \
    --osx-bundle-identifier "it.diecipunto5.agenda" \
    --add-data "image:image" \
    --collect-all PySide6 \
    --collect-submodules mysql.connector \
    --collect-submodules pdfplumber \
    --collect-submodules docx \
    --collect-submodules openpyxl \
    --hidden-import dotenv \
    --collect-all playwright \
    main.py

app="dist/10.5 Mario Ammirati.app"
plist="$app/Contents/Info.plist"
testo_whatsapp="L'agenda comanda WhatsApp solo per inviare i messaggi degli appuntamenti."
testo_schermo="L'agenda guarda la finestra di WhatsApp solo per capire se il messaggio è partito."

metti_testo() {
    local chiave="$1"
    local testo="$2"
    local valore
    valore=$(printf '%s' "$testo" | sed "s/'/'\\\\''/g")
    if /usr/libexec/PlistBuddy -c "Print :$chiave" "$plist" >/dev/null 2>&1; then
        /usr/libexec/PlistBuddy -c "Set :$chiave '$valore'" "$plist"
    else
        /usr/libexec/PlistBuddy -c "Add :$chiave string '$valore'" "$plist"
    fi
}
metti_testo NSAppleEventsUsageDescription "$testo_whatsapp"
metti_testo NSScreenCaptureUsageDescription "$testo_schermo"
if /usr/libexec/PlistBuddy -c "Print :LSMinimumSystemVersion" "$plist" >/dev/null 2>&1; then
    /usr/libexec/PlistBuddy -c "Set :LSMinimumSystemVersion 12.0" "$plist"
else
    /usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string 12.0" "$plist"
fi

xattr -cr "$app" 2>/dev/null || true
# Non si firma tutto l'albero: dentro Qt c'è un collegamento circolare e la firma
# si interrompe. Si firma solo il programma. La prima apertura resta col tasto destro.
eseguibile="$app/Contents/MacOS/10.5 Mario Ammirati"
if [[ -f "$eseguibile" ]]; then
    codesign --force --sign - "$eseguibile" || true
fi

# Un solo file da scaricare su Windows e copiare sul Mac.
# Dentro c'è l'app: Windows non la apre e non la trasforma in .exe.
pacchetto="dist/pacchetto"
rm -rf "$pacchetto"
mkdir -p "$pacchetto"
cp -R "$app" "$pacchetto/"
ln -s /Applications "$pacchetto/Applicazioni"
dmg="dist/10.5_Mario_Ammirati.dmg"
rm -f "$dmg"
hdiutil create -volname "10.5 Mario Ammirati" -srcfolder "$pacchetto" -ov -format UDZO "$dmg"
rm -rf "$pacchetto"

echo
echo "Applicazione pronta: $app"
echo "File da scaricare: $dmg"
echo "Copialo sul Mac e aprilo. Dentro c'è «10.5 Mario Ammirati.app»."
echo "La prima volta: tasto destro sull'icona, poi Apri."
echo "Per il database, metti il file .env accanto all'app."
