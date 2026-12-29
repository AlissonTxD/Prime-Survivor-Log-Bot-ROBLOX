
from tkinter import Tk, filedialog

import cv2
import pytesseract

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

TESSERACT_CONFIG = (
    "--oem 1 --psm 6 "
    "-c preserve_interword_spaces=1 "
    "-c load_system_dawg=0 -c load_freq_dawg=0"
)


def main():
    root = Tk()
    root.withdraw()

    image_path = filedialog.askopenfilename(
        title="Selecione uma imagem para o OCR",
        filetypes=[
            ("Imagens", "*.png *.jpg *.jpeg *.bmp *.webp"),
            ("Todos os arquivos", "*.*")
        ]
    )

    root.destroy()

    if not image_path:
        print("Nenhuma imagem selecionada.")
        return

    img = cv2.imread(image_path)

    if img is None:
        print("Erro ao carregar a imagem.")
        return

    text = pytesseract.image_to_string(
        img,
        lang="eng",
        config=TESSERACT_CONFIG
    )

    print("\n" + "=" * 50)
    print("RESULTADO DO OCR")
    print("=" * 50)
    print(text)
    print("=" * 50)


if __name__ == "__main__":
    main()
