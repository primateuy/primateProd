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
REPORTE_FRENTE = "primate_sale_proposal.action_report_proposal_front"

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
# 8 mm desde el borde inferior. La hoja mas apretada de la propuesta es la
# seccion 01, que termina en un pie de nota y deja 17 mm libres; la cotizacion
# estandar deja 46 mm. A 8 mm el pie no toca ninguna de las dos.
BASE_PIE = 8 * 72 / 25.4
VIOLETA_PIE = "#332158"
# La portada es la unica hoja a sangre sobre violeta oscuro: ahi el violeta no
# se leeria, asi que el pie va en el crema de la marca.
CREMA_PIE = "#F2EBE2"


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

        No hay contraportada: era una hoja con el patrón de la agencia y el
        sitio, sin nada más, y el sitio ahora va al pie de todas las hojas.
        """
        reporte = self.with_context(
            lang=orden._get_lang() or self.env.user.lang,
            # Sin esto el navegador de wkhtmltopdf hereda el contexto del
            # reporte de venta y la propuesta sale con la firma repetida.
            sale_include_signature=False,
        )
        frente = reporte._render_qweb_pdf(REPORTE_FRENTE, [orden.id])[0]
        completo = merge_pdf([frente, self._apply_sheet_background(pdf_cotizacion)])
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

    # ------------------------------------------------------------------
    # Pie de pagina con el sitio
    # ------------------------------------------------------------------

    def _get_footer_font(self):
        """Montserrat para el pie, con Helvetica de respaldo.

        Se registra una sola vez por proceso: ``registerFont`` es global de
        reportlab, no del documento.
        """
        if FUENTE_PIE in pdfmetrics.getRegisteredFontNames():
            return FUENTE_PIE
        try:
            pdfmetrics.registerFont(TTFont(FUENTE_PIE, file_path(RUTA_FUENTE_PIE)))
        except Exception:  # noqa: BLE001 - el pie sale igual con la de respaldo
            _logger.warning(
                "No se pudo cargar %s para el pie de la propuesta; se usa %s.",
                RUTA_FUENTE_PIE, FUENTE_PIE_ALTERNATIVA,
            )
            return FUENTE_PIE_ALTERNATIVA
        return FUENTE_PIE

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

        fuente = self._get_footer_font()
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

        pies = PdfReader(io.BytesIO(buffer_pie.getvalue())).pages
        escritor = PdfWriter()
        for pagina, pie in zip(paginas, pies):
            # Se mezcla el pie sobre la hoja y no al reves: asi la hoja
            # conserva sus anotaciones, que es donde viven los enlaces.
            pagina.merge_page(pie)
            escritor.add_page(pagina)

        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()
