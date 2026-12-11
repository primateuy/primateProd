#!/usr/bin/env python3
"""Extrae los assets graficos de la plantilla de propuesta de la agencia.

La plantilla ``Primate_-_PROPUESTA_COMERCIAL_2.pdf`` viene en A3 vertical
(841,89 x 1190,55 pt) y es practicamente todo arte vectorial: no hay imagenes
rasterizadas que se puedan extraer con ``pdfimages``. Por eso los fondos se
generan rasterizando la pagina a la resolucion que necesita el PDF final.

De la portada y la contraportada se quitan los textos placeholder a nivel de
contenido del PDF (sin pintar un rectangulo encima), de modo que el patron de
bananas que esta debajo queda intacto. El nombre del cliente y la fecha se
escriben despues como texto vivo desde QWeb.

Uso:
    .venv/bin/python docs/agencia/extraer_assets.py
"""

import io
import pathlib
import sys

import pymupdf
from PIL import Image

# A3 de la plantilla original.
ANCHO_A3 = 841.89
# Ancho del PNG de pagina completa: A4 a 150 dpi.
ANCHO_DESTINO = 1240
# El badge se extrae a 4x para que no pixele al imprimirlo chico.
ESCALA_BADGE = 4

AQUI = pathlib.Path(__file__).resolve().parent
PDF = AQUI / "Primate_-_PROPUESTA_COMERCIAL_2.pdf"
DESTINO = AQUI.parent.parent / "primate_sale_proposal" / "static" / "src" / "img"

# Recuadro del badge de banana del encabezado, en puntos de la pagina A3.
BADGE = pymupdf.Rect(705, 48, 784, 136)

# Textos placeholder que se eliminan de la portada.
PLACEHOLDERS_PORTADA = ("[NOMBRE DEL CLIENTE].", "[FECHA].")

# En la contraportada tambien se quita el texto: cuantizar la imagen a pocos
# colores se come el violeta del sitio web, que son cuatro pixeles contra un
# fondo beige. Se vuelve a escribir desde QWeb, nitido y traducible.
TEXTOS_CONTRAPORTADA = ("www.primate.uy",)

# Cuanto del patron de bananas sobrevive en el fondo de la cotizacion. A 1.0
# es el patron de la contraportada y compite con la tabla de precios; a 0.45
# se lee como marca de agua sobre hoja blanca, igual que las paginas 01 a 03.
ATENUACION_FONDO_HOJA = 0.45

# El fondo de la cotizacion se embebe una vez por cada hoja, asi que conviene
# que pese poco. A 100 dpi no se distingue del original ni ampliado al 300%,
# y ocupa la mitad.
DPI_FONDO_HOJA = 100
ANCHO_FONDO_HOJA = round(595.28 / 72 * DPI_FONDO_HOJA)


def _guardar_optimizado(pixmap, ruta, colores=128):
    """Guarda el pixmap como PNG con paleta reducida.

    Las paginas de la plantilla son colores planos, asi que cuantizar no se
    nota a simple vista y baja el peso casi diez veces. Importa porque estos
    fondos se embeben en cada PDF que se genera.
    """
    imagen = Image.open(io.BytesIO(pixmap.tobytes("png"))).convert("RGB")
    imagen.quantize(colors=colores, method=Image.MEDIANCUT).save(ruta, optimize=True)
    return ruta.stat().st_size


def _atenuar(imagen, factor, hacia=(255, 255, 255)):
    """Mezcla la imagen hacia un color plano para bajarle el contraste.

    Se mezcla hacia el blanco y no hacia el crema de la contraportada para que
    la hoja de la cotizacion quede del mismo color que las paginas de la
    propuesta.
    """
    plano = Image.new("RGB", imagen.size, hacia)
    return Image.blend(plano, imagen, factor)


def _quitar_textos(pagina, textos):
    """Elimina textos del contenido de la pagina sin tapar el arte de abajo."""
    encontrados = 0
    for texto in textos:
        for rect in pagina.search_for(texto):
            pagina.add_redact_annot(
                pymupdf.Rect(rect.x0 - 8, rect.y0 - 12, rect.x1 + 8, rect.y1 + 14)
            )
            encontrados += 1
    if encontrados:
        # Sin tocar imagenes ni arte vectorial: solo se borra la capa de texto.
        pagina.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_NONE,
            graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
        )
    return encontrados


def main():
    if not PDF.exists():
        sys.exit(f"No esta la plantilla de la agencia en {PDF}")
    DESTINO.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(PDF)
    escala = ANCHO_DESTINO / ANCHO_A3
    matriz = pymupdf.Matrix(escala, escala)

    # --- Portada: pagina 1 sin los placeholders de cliente y fecha ---------
    portada = doc[0]
    quitados = _quitar_textos(portada, PLACEHOLDERS_PORTADA)
    peso = _guardar_optimizado(
        portada.get_pixmap(matrix=matriz), DESTINO / "portada_fondo.png"
    )
    print(f"portada_fondo.png        {peso // 1024} KB ({quitados} placeholders quitados)")

    # --- Contraportada: solo el patron, sin el texto -----------------------
    # Es un patron de linea sobre fondo plano: con 16 colores no se nota la
    # diferencia y pesa la mitad.
    contraportada = doc[4]
    quitados = _quitar_textos(contraportada, TEXTOS_CONTRAPORTADA)
    peso = _guardar_optimizado(
        contraportada.get_pixmap(matrix=matriz),
        DESTINO / "contraportada_fondo.png",
        colores=16,
    )
    print(f"contraportada_fondo.png  {peso // 1024} KB "
          f"({quitados} textos quitados)")

    # --- Fondo de las hojas de la cotizacion estandar ----------------------
    # La cotizacion de Odoo no pinta fondo, asi que este patron se puede
    # colocar por debajo de cada una de sus paginas sin tocar su plantilla.
    patron = Image.open(
        io.BytesIO(contraportada.get_pixmap(matrix=matriz).tobytes("png"))
    ).convert("RGB")
    ruta_hoja = DESTINO / "fondo_hoja.png"
    alto_hoja = round(ANCHO_FONDO_HOJA * 841.89 / 595.28)
    _atenuar(patron, ATENUACION_FONDO_HOJA).resize(
        (ANCHO_FONDO_HOJA, alto_hoja), Image.LANCZOS
    ).quantize(colors=32, method=Image.MEDIANCUT).save(ruta_hoja, optimize=True)
    print(f"fondo_hoja.png           {ruta_hoja.stat().st_size // 1024} KB "
          f"({ANCHO_FONDO_HOJA}x{alto_hoja}, patron al "
          f"{int(ATENUACION_FONDO_HOJA * 100)}%)")

    # --- Badge de banana del encabezado, con fondo transparente ------------
    # La pagina 2 tiene fondo blanco sin pintar, asi que alpha=True deja
    # transparente todo lo que no sea el badge.
    badge = doc[1].get_pixmap(
        matrix=pymupdf.Matrix(ESCALA_BADGE, ESCALA_BADGE), clip=BADGE, alpha=True
    )
    badge.save(DESTINO / "banana_badge.png")
    print(f"banana_badge.png         ({badge.width}x{badge.height})")

    # El mismo badge sirve de icono por defecto para los componentes de la
    # propuesta que no tengan imagen propia.
    badge.save(DESTINO / "componente_placeholder.png")
    print("componente_placeholder.png")


if __name__ == "__main__":
    main()
