from PIL import Image

# ATTENZIONE: Assicurati di convertire prima le immagini da .jpg a .png e rimuovere lo sfondo.
# Aggiorna la lista qui sotto con i nuovi nomi dei file .png:

immagini = [
    "image/cestino.png",   
    "image/modifica.png", 
    "image/whastapp.png",
    "image/uomo.png",
    "image/donna.png",
    
]

# Dimensioni standard per un'icona professionale
icon_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

for percorso in immagini:
    try:
        with Image.open(percorso) as img:
            # Assicurati che l'immagine supporti la trasparenza (RGBA) prima di salvarla come .ico
            if img.mode != 'RGBA':
                # Se non ha un canale alfa, prova a convertirlo (questo potrebbe creare un bordo bianco se lo sfondo originale non è uniforme)
                img = img.convert('RGBA')

            # Crea il nome del file di output (es. "image/cestino.ico")
            nome_output = percorso.rsplit(".", 1)[0] + ".ico"
            
            # Salva l'immagine come icona multi-risoluzione mantenendo la trasparenza
            img.save(nome_output, format="ICO", sizes=icon_sizes)
            print(f"Convertito con successo: {nome_output}")
            
    except FileNotFoundError:
        print(f"Attenzione: Il file '{percorso}' non è stato trovato. Controlla di aver convertito il file in .png nella cartella 'image'.")