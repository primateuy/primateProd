# -*- coding: utf-8 -*-
"""Integracion de la propuesta en el PDF de la cotizacion.

La propuesta no es un reporte aparte: se concatena **dentro** del PDF que
genera ``sale.action_report_saleorder``. Esto importa porque ese es el mismo
PDF que se descarga desde el portal y el que Odoo adjunta al chatter cuando el
cliente firma, asi que la propuesta viaja con la firma sin hacer nada extra.

El enganche es ``_render_qweb_pdf_prepare_streams``, el mismo que usa
``sale_pdf_quote_builder`` del core para pegar portadas y fichas de producto.
No dependemos de ese modulo: solo del gancho, que esta en ``base``.
"""

import io
import logging

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from odoo import models
from odoo.tools import file_open, file_path
from odoo.tools.pdf import NameObject, PdfReader, PdfWriter, merge_pdf

_logger = logging.getLogger(__name__)

REPORTE_COTIZACION = "sale.report_saleorder"
REPORTE_PORTADA = "primate_sale_proposal.action_report_proposal_cover"
REPORTE_SECCION = "primate_sale_proposal.action_report_proposal_section_page"

# Patron de la agencia atenuado, para usar de fondo de la cotizacion estandar.
# Lo genera docs/agencia/extraer_assets.py desde el PDF de la agencia.
FONDO_HOJA = "primate_sale_proposal/static/src/img/fondo_hoja.png"

# --- Pie de pagina con el sitio -------------------------------------------
SITIO_POR_DEFECTO = "www.primate.uy"
FUENTE_PIE = "PrimatePieMontserrat"
# Montserrat viene en el core de Odoo (addons/web), igual que en el CSS de las
# plantillas: no hace falta duplicar la fuente en este modulo.
RUTA_FUENTE_PIE = "web/static/fonts/google/Montserrat/Montserrat-SemiBold.ttf"
FUENTE_PIE_ALTERNATIVA = "Helvetica-Bold"
TAMANO_PIE = 8  # pt
# 8 mm desde el borde inferior. Las hojas de la propuesta reservan 14 mm de
# margen abajo, asi que a 8 mm el pie cae en la banda y nunca toca el texto,
# por largo que sea el recuadro; la cotizacion estandar deja 46 mm.
BASE_PIE = 8 * 72 / 25.4
VIOLETA_PIE = "#332158"
# La portada es la unica hoja a sangre sobre violeta oscuro: ahi el violeta no
# se leeria, asi que el pie va en el crema de la marca.
CREMA_PIE = "#F2EBE2"

# --- Volanta de cada seccion ----------------------------------------------
# Se estampa con reportlab y no se escribe en la banda de encabezado: ahi el
# texto depende de que wkhtmltopdf cargue la fuente web, y cuando no llega no
# cae a la de respaldo sino que no dibuja nada. Con reportlab la fuente sale
# del disco y la volanta no depende de la red.
FUENTE_VOLANTA = "PrimateVolantaMontserrat"
RUTA_FUENTE_VOLANTA = "web/static/fonts/google/Montserrat/Montserrat-Bold.ttf"
TAMANO_VOLANTA = 12.3  # pt, como `.pp-kicker` en el CSS
# Mismas medidas que tenia la volanta cuando se dibujaba en el cuerpo: 18 mm
# desde la izquierda y la linea base a 17,8 mm del borde superior.
IZQUIERDA_VOLANTA = 18 * 72 / 25.4
BASE_VOLANTA = 17.8 * 72 / 25.4
ESPACIADO_VOLANTA = 0.02 * TAMANO_VOLANTA  # `letter-spacing: .02em`


def _sitio_de(compania):
    """Dominio del sitio de la compañía, sin esquema ni barra final."""
    sitio = (compania.website or "").strip()
    if not sitio:
        return SITIO_POR_DEFECTO
    return sitio.split("//")[-1].rstrip("/") or SITIO_POR_DEFECTO


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _render_qweb_pdf_prepare_streams(self, report_ref, data, res_ids=None):
        """Agrega portada y contenido al PDF de la cotización."""
        resultado = super()._render_qweb_pdf_prepare_streams(
            report_ref, data, res_ids=res_ids
        )
        for orden in self._get_orders_needing_proposal(report_ref, res_ids):
            flujo_original = resultado.get(orden.id, {}).get("stream")
            if not flujo_original:
                continue
            try:
                combinado = self._build_proposal_pdf(orden, flujo_original.getvalue())
            except Exception:  # noqa: BLE001 - el PDF estandar tiene que salir igual
                _logger.exception(
                    "No se pudo armar la propuesta de la cotización %s; "
                    "se devuelve el PDF estándar.", orden.name
                )
                continue
            resultado[orden.id]["stream"] = io.BytesIO(combinado)

        return resultado

    def _get_orders_needing_proposal(self, report_ref, res_ids):
        """Cotizaciones a las que hay que pegarles la propuesta.

        Fuera del override para poder probar la guarda sin invocar
        wkhtmltopdf: una orden sin propuesta, o con la propuesta activada pero
        sin nada escrito, no tiene que tocar el PDF estándar.
        """
        if self._get_report(report_ref).report_name != REPORTE_COTIZACION:
            return self.env["sale.order"]
        ordenes = self.env["sale.order"].browse(res_ids or []).exists()
        con_propuesta = ordenes.filtered(lambda o: o._proposal_is_active())
        for orden in con_propuesta - con_propuesta.filtered(
            lambda o: o._has_proposal_content()
        ):
            _logger.info(
                "Cotización %s: propuesta activada pero sin contenido; "
                "el PDF sale como el estándar.", orden.name
            )
        return con_propuesta.filtered(lambda o: o._has_proposal_content())

    def _build_proposal_pdf(self, orden, pdf_cotizacion):
        """Arma el PDF completo en el orden acordado.

        portada -> páginas 01, 02 y 03 -> cotización estándar

        La portada y el contenido son dos reportes y no uno porque usan
        formatos de página distintos: la portada va a sangre y las páginas de
        contenido necesitan margen arriba y abajo, que es donde wkhtmltopdf
        dibuja la volanta y el pie de cada hoja.

        No hay contraportada: era una hoja con el patrón de la agencia y el
        sitio, sin nada más, y el sitio ahora va al pie de todas las hojas.
        """
        idioma = orden._get_lang() or self.env.user.lang
        reporte = self.with_context(
            lang=idioma,
            # Sin esto el navegador de wkhtmltopdf hereda el contexto del
            # reporte de venta y la propuesta sale con la firma repetida.
            sale_include_signature=False,
        )
        partes = [reporte._render_qweb_pdf(REPORTE_PORTADA, [orden.id])[0]]
        volantas = [None]  # la portada no lleva volanta

        # Con el idioma del cliente: la volanta que se estampa es la misma
        # cadena traducida que arma las secciones.
        for seccion in orden.with_context(lang=idioma)._get_proposal_sections():
            if not seccion["boxes"]:
                continue
            pdf_seccion = reporte.with_context(
                proposal_section_key=seccion["key"]
            )._render_qweb_pdf(REPORTE_SECCION, [orden.id])[0]
            pdf_seccion = self._apply_section_background(
                pdf_seccion, seccion["sheet_bg"]
            )
            partes.append(pdf_seccion)
            volantas += [seccion["kicker"]] * len(
                PdfReader(io.BytesIO(pdf_seccion)).pages
            )

        partes.append(self._apply_sheet_background(pdf_cotizacion))
        completo = merge_pdf(partes)
        completo = self._stamp_section_kickers(completo, volantas)
        return self._stamp_site_footer(completo, _sitio_de(orden.company_id))

    # ------------------------------------------------------------------
    # Fondo de marca en las hojas de la cotizacion
    # ------------------------------------------------------------------

    def _get_sheet_background_pdf(self):
        """PDF de una pagina con el patron de la agencia.

        Se arma desde el PNG con Pillow en vez de con QWeb a proposito: no
        necesita que wkhtmltopdf alcance el servidor por HTTP, asi que
        tampoco depende de ``report.url``.
        """
        with file_open(FONDO_HOJA, "rb") as archivo:
            imagen = Image.open(archivo).convert("RGB")
            flujo = io.BytesIO()
            # Tiene que coincidir con DPI_FONDO_HOJA de
            # docs/agencia/extraer_assets.py, que es lo que define el tamaño
            # de hoja que sale de Pillow.
            imagen.save(flujo, format="PDF", resolution=100.0)
        return flujo.getvalue()

    def _apply_sheet_background(self, pdf_cotizacion):
        """Coloca el patron por debajo de cada pagina de la cotizacion.

        La plantilla de ``sale`` no pinta fondo, asi que alcanza con dibujar el
        patron primero y el contenido encima: no hay que tocar el reporte
        estandar de Odoo ni su hoja de estilos.

        El fondo se lee de un unico ``PdfReader`` para todas las paginas: el
        escritor clona cada objeto de origen una sola vez, asi que la imagen
        queda embebida una sola vez por mas paginas que tenga la cotizacion.
        """
        paginas = PdfReader(io.BytesIO(pdf_cotizacion)).pages
        if not paginas:
            return pdf_cotizacion

        fondo = PdfReader(io.BytesIO(self._get_sheet_background_pdf())).pages[0]
        # El PNG se rasterizo desde un A3 y la cotizacion la arma wkhtmltopdf
        # en A4: los puntos no coinciden por decimas, asi que se ajusta el
        # fondo a la hoja en vez de asumir que calzan. Se usan ``scale_to`` y
        # ``merge_page``, que son los dos nombres que existen tanto en PyPDF2
        # 2.x como en pypdf 3 y 4, cualquiera de los cuales puede estar detras
        # de ``odoo.tools.pdf`` segun el entorno.
        fondo.scale_to(
            float(paginas[0].mediabox.width), float(paginas[0].mediabox.height)
        )

        escritor = PdfWriter()
        for pagina in paginas:
            hoja = escritor.add_blank_page(
                width=float(pagina.mediabox.width),
                height=float(pagina.mediabox.height),
            )
            hoja.merge_page(fondo)
            hoja.merge_page(pagina)
            # merge_page no copia las anotaciones, que es donde viven los
            # enlaces de la cotizacion.
            anotaciones = pagina.get("/Annots")
            if anotaciones:
                hoja[NameObject("/Annots")] = anotaciones

        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()

    def _apply_section_background(self, pdf_seccion, color):
        """Pinta el color de la seccion por detras de cada hoja.

        wkhtmltopdf dibuja el fondo del cuerpo solo hasta donde llega el
        texto: en la ultima hoja de cada seccion quedaba una franja blanca
        debajo del ultimo recuadro, y las bandas de margen tampoco se
        pintaban. Pintarlo aca cubre la hoja entera, a sangre.
        """
        if not color:
            return pdf_seccion
        paginas = PdfReader(io.BytesIO(pdf_seccion)).pages
        if not paginas:
            return pdf_seccion

        buffer = io.BytesIO()
        lienzo = canvas.Canvas(buffer)
        for pagina in paginas:
            ancho = float(pagina.mediabox.width)
            alto = float(pagina.mediabox.height)
            lienzo.setPageSize((ancho, alto))
            lienzo.setFillColor(HexColor(color))
            lienzo.rect(0, 0, ancho, alto, stroke=0, fill=1)
            lienzo.showPage()
        lienzo.save()

        fondos = PdfReader(io.BytesIO(buffer.getvalue())).pages
        escritor = PdfWriter()
        for pagina, fondo in zip(paginas, fondos):
            hoja = escritor.add_blank_page(
                width=float(pagina.mediabox.width),
                height=float(pagina.mediabox.height),
            )
            hoja.merge_page(fondo)
            hoja.merge_page(pagina)
            anotaciones = pagina.get("/Annots")
            if anotaciones:
                hoja[NameObject("/Annots")] = anotaciones

        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()

    # ------------------------------------------------------------------
    # Volanta y pie estampados sobre el PDF ya armado
    # ------------------------------------------------------------------

    def _get_font(self, nombre, ruta):
        """Registra una Montserrat del core, con Helvetica de respaldo.

        Se registra una sola vez por proceso: ``registerFont`` es global de
        reportlab, no del documento.
        """
        if nombre in pdfmetrics.getRegisteredFontNames():
            return nombre
        try:
            pdfmetrics.registerFont(TTFont(nombre, file_path(ruta)))
        except Exception:  # noqa: BLE001 - el texto sale igual con la de respaldo
            _logger.warning(
                "No se pudo cargar %s para la propuesta; se usa %s.",
                ruta, FUENTE_PIE_ALTERNATIVA,
            )
            return FUENTE_PIE_ALTERNATIVA
        return nombre

    def _stamp_section_kickers(self, pdf_completo, volantas):
        """Escribe la volanta de cada sección en la banda de arriba.

        ``volantas`` trae un texto por hoja, o None en las que no llevan: la
        portada y las de la cotización estándar. Las hojas que sobran, porque
        la lista es más corta que el PDF, quedan sin volanta.

        Va acá y no en el HTML de la banda porque en un documento de
        encabezado wkhtmltopdf no espera a la fuente web y, si no llega, deja
        el texto sin dibujar. La fuente de reportlab sale del disco.
        """
        if not any(volantas):
            return pdf_completo
        paginas = PdfReader(io.BytesIO(pdf_completo)).pages
        if not paginas:
            return pdf_completo

        fuente = self._get_font(FUENTE_VOLANTA, RUTA_FUENTE_VOLANTA)
        buffer = io.BytesIO()
        lienzo = canvas.Canvas(buffer)
        for indice, pagina in enumerate(paginas):
            alto = float(pagina.mediabox.height)
            lienzo.setPageSize((float(pagina.mediabox.width), alto))
            texto = volantas[indice] if indice < len(volantas) else None
            if texto:
                lienzo.setFont(fuente, TAMANO_VOLANTA)
                lienzo.setFillColor(HexColor(VIOLETA_PIE))
                objeto = lienzo.beginText(IZQUIERDA_VOLANTA, alto - BASE_VOLANTA)
                objeto.setCharSpace(ESPACIADO_VOLANTA)
                objeto.textOut(texto)
                lienzo.drawText(objeto)
            lienzo.showPage()
        lienzo.save()

        return self._merge_stamp(pdf_completo, buffer.getvalue())

    def _merge_stamp(self, pdf_completo, pdf_estampa):
        """Mezcla un PDF de estampas, hoja a hoja, sobre el PDF ya armado."""
        paginas = PdfReader(io.BytesIO(pdf_completo)).pages
        estampas = PdfReader(io.BytesIO(pdf_estampa)).pages
        escritor = PdfWriter()
        for pagina, estampa in zip(paginas, estampas):
            # Se mezcla la estampa sobre la hoja y no al reves: asi la hoja
            # conserva sus anotaciones, que es donde viven los enlaces.
            pagina.merge_page(estampa)
            escritor.add_page(pagina)
        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()

    def _stamp_site_footer(self, pdf_completo, sitio):
        """Escribe el sitio al pie de todas las hojas del PDF ya armado.

        Va sobre el PDF final y no en cada plantilla porque las hojas vienen de
        dos reportes distintos: la propuesta, que es a sangre y no tiene margen
        donde wkhtmltopdf pueda poner un pie, y la cotizacion estandar, cuyo
        ``web.external_layout`` es de ``base`` y lo comparten **todas** las
        companias de la base. Estampar aca deja el pie parejo en las dos sin
        tocar ningun layout compartido.
        """
        if not sitio:
            return pdf_completo
        paginas = PdfReader(io.BytesIO(pdf_completo)).pages
        if not paginas:
            return pdf_completo

        fuente = self._get_font(FUENTE_PIE, RUTA_FUENTE_PIE)
        buffer_pie = io.BytesIO()
        lienzo = canvas.Canvas(buffer_pie)
        for indice, pagina in enumerate(paginas):
            ancho = float(pagina.mediabox.width)
            lienzo.setPageSize((ancho, float(pagina.mediabox.height)))
            lienzo.setFont(fuente, TAMANO_PIE)
            lienzo.setFillColor(HexColor(CREMA_PIE if indice == 0 else VIOLETA_PIE))
            lienzo.drawCentredString(ancho / 2.0, BASE_PIE, sitio)
            lienzo.showPage()
        lienzo.save()

        return self._merge_stamp(pdf_completo, buffer_pie.getvalue())
