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

from odoo import models
from odoo.tools import file_open
from odoo.tools.pdf import NameObject, PdfReader, PdfWriter, merge_pdf

_logger = logging.getLogger(__name__)

REPORTE_COTIZACION = "sale.report_saleorder"
REPORTE_FRENTE = "primate_sale_proposal.action_report_proposal_front"
REPORTE_DORSO = "primate_sale_proposal.action_report_proposal_back"

# Patron de la agencia atenuado, para usar de fondo de la cotizacion estandar.
# Lo genera docs/agencia/extraer_assets.py desde el PDF de la agencia.
FONDO_HOJA = "primate_sale_proposal/static/src/img/fondo_hoja.png"


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _render_qweb_pdf_prepare_streams(self, report_ref, data, res_ids=None):
        """Agrega portada, contenido y contraportada al PDF de la cotización."""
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

        portada -> páginas 01, 02 y 03 -> cotización estándar -> contraportada
        """
        reporte = self.with_context(
            lang=orden._get_lang() or self.env.user.lang,
            # Sin esto el navegador de wkhtmltopdf hereda el contexto del
            # reporte de venta y la propuesta sale con la firma repetida.
            sale_include_signature=False,
        )
        frente = reporte._render_qweb_pdf(REPORTE_FRENTE, [orden.id])[0]
        dorso = reporte._render_qweb_pdf(REPORTE_DORSO, [orden.id])[0]
        return merge_pdf([frente, self._apply_sheet_background(pdf_cotizacion), dorso])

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
