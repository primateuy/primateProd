# -*- coding: utf-8 -*-
"""Pruebas de la propuesta: contenido, portal y PDF."""

import io

from lxml import html

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfReader, PdfWriter

from odoo.addons.primate_sale_proposal.models.ir_actions_report import (
    SITIO_POR_DEFECTO,
    _sitio_de,
)


@tagged("post_install", "-at_install")
class TestSaleProposal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # La propuesta ahora depende tambien del flag de la compania: sin esto
        # toda cotizacion se comporta como una cotizacion estandar y no hay
        # nada que probar. Ver `test_compania_sin_propuesta_*`.
        cls.env.company.sale_proposal_enabled = True
        cls.partner = cls.env["res.partner"].create({"name": "Cliente Propuesta"})
        Producto = cls.env["product.product"]
        cls.horas = Producto.create({
            "name": "Horas de prueba",
            "type": "service",
            "list_price": 50.0,
        })
        cls.app_contabilidad = Producto.create({
            "name": "Contabilidad", "type": "service",
        })
        cls.app_inventario = Producto.create({
            "name": "Inventario", "type": "service",
        })
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.partner.id,
            "proposal_enabled": True,
            "proposal_company": "<p>Una empresa de prueba.</p>",
        })

    def _add_line(self, componente, seccion=None, texto=None, cantidad=10):
        return self.env["sale.estimation.line"].create({
            "order_id": self.order.id,
            "component_product_id": componente.id,
            "target_product_id": self.horas.id,
            "quantity": cantidad,
            "price_unit": 50.0,
            "show_in_proposal": bool(seccion),
            "proposal_section": seccion,
            "proposal_description": texto,
        })

    # --- Contenido ----------------------------------------------------

    def test_apps_se_deduplican_por_componente(self):
        """El mismo componente con dos perfiles se muestra una sola vez."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self._add_line(self.app_inventario, "apps", "<p>Inventario.</p>")

        apps = self.order._get_proposal_apps()

        self.assertEqual(len(apps), 2)
        self.assertEqual(
            {app["component"] for app in apps},
            {self.app_contabilidad, self.app_inventario},
        )

    def test_lineas_sin_marcar_no_viajan_a_la_propuesta(self):
        """Lo que no se marca queda solo en la estimación interna."""
        self._add_line(self.app_contabilidad, "apps", "<p>Sí viaja.</p>")
        self._add_line(self.app_inventario, None, None)

        apps = self.order._get_proposal_apps()

        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["component"], self.app_contabilidad)

    def test_sin_contenido_no_hay_propuesta(self):
        """Activar el interruptor sin escribir nada no agrega páginas."""
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": True,
        })
        self.assertFalse(orden._has_proposal_content())

    def test_seccion_requerida_si_se_muestra(self):
        """No se puede marcar una línea sin decir en qué sección va."""
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.env["sale.estimation.line"].create({
                "order_id": self.order.id,
                "target_product_id": self.horas.id,
                "quantity": 1,
                "show_in_proposal": True,
            })

    # --- Portal -------------------------------------------------------

    def test_la_estimacion_no_aparece_en_el_portal(self):
        """El desglose por componente no llega al cliente, solo el total.

        Dos líneas de estimación contra el mismo producto destino: el cliente
        tiene que ver la cantidad agregada (300) y nunca el desglose
        (137 y 163), que es justamente lo que hoy vive en el Excel interno.
        """
        linea = self._add_line(
            self.app_contabilidad, "apps", "<p>Contabilidad.</p>", cantidad=137
        )
        linea.name = "Reservado: horas de ajuste no declaradas"
        self._add_line(self.app_inventario, None, None, cantidad=163)
        self.order.action_generate_order_lines()

        html = self._render_portal_content(self.order)

        self.assertIn("Contabilidad", html, "La aplicación sí tiene que estar")
        self.assertIn("300", html, "El total sí se muestra")
        self.assertNotIn("137", html, "El desglose por componente no se muestra")
        self.assertNotIn("163", html, "El desglose por componente no se muestra")
        self.assertNotIn(
            "Reservado", html, "La descripción interna no se muestra"
        )

    def test_portal_sin_propuesta_no_agrega_secciones(self):
        """Con la propuesta apagada, el portal queda como el estándar."""
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": False,
        })

        html = self._render_portal_content(orden)

        self.assertNotIn("o_pp_cover", html)
        self.assertNotIn("o_pp_section", html)
        self.assertNotIn("PROPUESTA ECONÓMICA", html)

    def test_portada_en_el_portal(self):
        """El que entra por el enlace ve la misma portada que trae el PDF.

        El reclamo que la origina: la propuesta del portal arrancaba en la
        página 02, sin la portada, así que el enlace y el adjunto no se
        parecían.
        """
        html = self._render_portal_content(self.order)

        self.assertIn("o_pp_cover", html)
        self.assertIn("portada_fondo.png", html)
        self.assertIn(self.partner.name, html, "Falta el cliente en la portada")
        self.assertIn(
            self.order._get_proposal_date_label(), html,
            "Falta la fecha en la portada",
        )

    def test_portada_solo_si_hay_contenido(self):
        """Interruptor activado pero nada escrito: el portal va sin portada.

        Es la misma regla que el PDF, que en ese caso sale como una cotización
        estándar. Si las dos no se condicionan igual, el enlace y el adjunto
        vuelven a mostrar cosas distintas.
        """
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": True,
        })
        self.assertFalse(orden._has_proposal_content())

        self.assertNotIn("o_pp_cover", self._render_portal_content(orden))

    def _render_portal_content(self, orden):
        """Renderiza el contenido de portal como lo hace el controlador."""
        from odoo.tools import is_html_empty
        return str(self.env["ir.qweb"]._render(
            "sale.sale_order_portal_content",
            {
                "sale_order": orden,
                "report_type": "html",
                "invoices": self.env["account.move"],
                "product_documents": self.env["product.document"],
                "display_discount": False,
                "portal_confirmation": False,
                "success": False,
                "error": False,
                "is_html_empty": is_html_empty,
            },
        ))

    # --- PDF ----------------------------------------------------------

    # Se prueba el HTML de los reportes y no los bytes del PDF a proposito:
    # dentro de una transaccion de test wkhtmltopdf no llega al servidor para
    # resolver los assets y devuelve un PDF vacio. El HTML es lo que escribe
    # este modulo; que wkhtmltopdf lo imprima es responsabilidad de Odoo.

    PORTADA = "primate_sale_proposal.action_report_proposal_cover"
    SECCION = "primate_sale_proposal.action_report_proposal_section_page"
    CLAVES = ("context", "scope", "implementation")
    # xpath por clase, como el que usa Odoo para repartir cuerpos y bandas
    CLASE = "//div[contains(concat(' ', normalize-space(@class), ' '), ' %s ')]"

    def _render(self, reporte, orden, **contexto):
        crudo = self.env["ir.actions.report"].with_context(
            **contexto
        )._render_qweb_html(reporte, [orden.id])[0]
        return crudo.decode("utf-8") if isinstance(crudo, bytes) else str(crudo)

    def _render_seccion(self, clave, orden):
        """Una sola sección, que es como se renderiza para el PDF."""
        return self._render(self.SECCION, orden, proposal_section_key=clave)

    def _render_front(self, orden):
        """Portada y las tres secciones, que es lo que se pega en el PDF."""
        return self._render(self.PORTADA, orden) + "".join(
            self._render_seccion(clave, orden) for clave in self.CLAVES
        )

    def test_pdf_sin_propuesta_no_se_toca(self):
        """Con la propuesta apagada, el override no entra: PDF estándar."""
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": False,
        })
        reporte = self.env["ir.actions.report"]

        alcanzadas = reporte._get_orders_needing_proposal(
            "sale.action_report_saleorder", [orden.id, self.order.id]
        )

        self.assertNotIn(orden, alcanzadas)

    def test_otros_reportes_no_se_tocan(self):
        """El override solo actúa sobre el reporte de cotización."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        reporte = self.env["ir.actions.report"]

        alcanzadas = reporte._get_orders_needing_proposal(
            "sale.action_report_pro_forma_invoice", [self.order.id]
        )

        self.assertFalse(alcanzadas)

    # --- Guarda por compania ------------------------------------------

    def test_compania_sin_propuesta_no_toca_el_pdf(self):
        """Con la compañía sin propuesta, el PDF sale como el estándar.

        Es el caso de una cotización vieja que quedó con el interruptor
        marcado en una compañía que nunca pidió la propuesta.
        """
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self.env.company.sale_proposal_enabled = False
        reporte = self.env["ir.actions.report"]

        alcanzadas = reporte._get_orders_needing_proposal(
            "sale.action_report_saleorder", [self.order.id]
        )

        self.assertFalse(alcanzadas)
        self.assertTrue(
            self.order.proposal_enabled,
            "El interruptor de la cotización no se toca: lo que manda es la compañía",
        )

    def test_compania_sin_propuesta_no_agrega_secciones_en_el_portal(self):
        """Con la compañía sin propuesta, el portal queda como el estándar."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self.env.company.sale_proposal_enabled = False

        html = self._render_portal_content(self.order)

        self.assertNotIn("o_pp_section", html)
        self.assertNotIn("PROPUESTA ECONÓMICA", html)

    def test_otra_compania_no_hereda_la_propuesta(self):
        """El flag es por compañía: prenderlo en una no lo prende en la otra."""
        otra = self.env["res.company"].create({"name": "Compañía sin propuesta"})
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "company_id": otra.id,
            "proposal_enabled": True,
        })

        self.assertFalse(orden.proposal_available)
        self.assertFalse(orden._proposal_is_active())
        self.assertTrue(self.order.proposal_available)

    def test_propuesta_sin_contenido_no_toca_el_pdf(self):
        """Activar el interruptor y no escribir nada deja el PDF estándar."""
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": True,
        })
        reporte = self.env["ir.actions.report"]

        alcanzadas = reporte._get_orders_needing_proposal(
            "sale.action_report_saleorder", [orden.id]
        )

        self.assertFalse(alcanzadas)

    def test_cotizacion_con_propuesta_si_se_envuelve(self):
        """Con contenido, la orden sí entra al armado del PDF."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        reporte = self.env["ir.actions.report"]

        alcanzadas = reporte._get_orders_needing_proposal(
            "sale.action_report_saleorder", [self.order.id]
        )

        self.assertIn(self.order, alcanzadas)

    def test_front_lleva_portada_y_las_tres_secciones(self):
        """El reporte de frente arma portada y las secciones con contenido."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self.order.proposal_phase_discovery = "<p>Relevamiento.</p>"

        html = self._render_front(self.order)

        self.assertIn("pp-cover", html, "Falta la portada")
        self.assertIn("portada_fondo.png", html)
        # La volanta ya no esta en el HTML: se estampa sobre el PDF. Las
        # secciones se reconocen por su titulo.
        self.assertIn("PARTE DE TU NEGOCIO", html)
        self.assertIn("ODOO PARA TU EMPRESA", html)
        self.assertIn("CONSTRUIMOS JUNTOS", html)
        self.assertIn(
            self.partner.name, html, "La portada lleva el nombre del cliente"
        )

    def test_cada_seccion_trae_una_banda_y_un_cuerpo(self):
        """Cada corrida es una sección: una banda arriba, una abajo, un cuerpo."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        self.order.proposal_phase_discovery = "<p>Relevamiento.</p>"

        for clave in self.CLAVES:
            arbol = html.fromstring(self._render_seccion(clave, self.order))
            self.assertEqual(len(arbol.xpath(self.CLASE % "header")), 1, clave)
            self.assertEqual(len(arbol.xpath(self.CLASE % "footer")), 1, clave)
            self.assertEqual(len(arbol.xpath(self.CLASE % "article")), 1, clave)

    def test_la_volanta_no_queda_dentro_del_cuerpo(self):
        """La volanta no se dibuja en el cuerpo: se estampa después.

        Repetida dentro del cuerpo con `table-header-group`, wkhtmltopdf la
        dibujaba **encima** del texto cuando un recuadro era más alto que la
        hoja, porque no sabe partir una fila de tabla.
        """
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")

        crudo = self._render_seccion("scope", self.order)
        arbol = html.fromstring(crudo)

        self.assertFalse(
            arbol.xpath("//table[contains(@class, 'pp-sheet')]//thead"),
            "La hoja no puede traer thead: ahí vivía la volanta repetida",
        )
        self.assertNotIn("pp-kicker", crudo)

    def test_la_banda_no_declara_fuentes_web(self):
        """Sin `@font-face` en la banda.

        En un documento de encabezado wkhtmltopdf no espera a que cargue la
        fuente y, si no llega, no cae a la de respaldo: deja el texto sin
        dibujar. Por eso la banda lleva solo color e imagen.
        """
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")

        arbol = html.fromstring(self._render_seccion("scope", self.order))

        banda = arbol.xpath(self.CLASE % "header")[0]
        self.assertNotIn("@font-face", html.tostring(banda, encoding="unicode"))

    def test_el_color_de_la_hoja_es_dato_de_la_seccion(self):
        """La 02 va sobre crema y las otras dos en blanco."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")

        colores = {
            s["key"]: s["sheet_bg"]
            for s in self.order._get_proposal_sections()
        }
        self.assertEqual(colores["scope"], "#F2EBE2")
        self.assertIsNone(colores["context"])
        self.assertIsNone(colores["implementation"])

    def test_el_fondo_se_estampa_y_cubre_la_hoja_entera(self):
        """wkhtmltopdf pinta solo hasta donde llega el texto.

        Por eso el color no va en el HTML sino estampado por detrás: si no,
        la última hoja de la sección queda blanca bajo el último recuadro.
        """
        reporte = self.env["ir.actions.report"]
        pdf = self._pdf_de_prueba(paginas=1)

        self.assertEqual(reporte._apply_section_background(pdf, None), pdf)

        pintado = reporte._apply_section_background(pdf, "#F2EBE2")
        pagina = PdfReader(io.BytesIO(pintado)).pages[0]
        self.assertEqual(len(PdfReader(io.BytesIO(pintado)).pages), 1)
        # El color sale del contenido de la hoja, no de un recorte.
        self.assertIn(
            b"0.949", pagina.get_contents().get_data()  # 242/255 del crema
        )

    def test_la_banda_no_pinta_el_fondo(self):
        """El color lo estampa el reporte: la banda solo lleva el badge."""
        self._add_line(self.app_contabilidad, "apps", "<p>Contabilidad.</p>")
        crudo = self._render_seccion("scope", self.order)

        self.assertNotIn("background-color: #F2EBE2", crudo.split("<div")[0])
        self.assertIn("pp-badge", crudo)

    def test_la_portada_va_sin_bandas(self):
        """La portada es a sangre: sin bandas, y con su propio formato."""
        crudo = self._render(self.PORTADA, self.order)
        arbol = html.fromstring(crudo)

        self.assertFalse(arbol.xpath(self.CLASE % "header"))
        self.assertFalse(arbol.xpath(self.CLASE % "footer"))
        self.assertIn("pp-cover", crudo)

        self.assertEqual(
            self.env.ref(
                "primate_sale_proposal.action_report_proposal_cover"
            ).paperformat_id.margin_top,
            0,
        )
        self.assertEqual(
            self.env.ref(
                "primate_sale_proposal.action_report_proposal_section_page"
            ).paperformat_id.margin_top,
            30,
            "Sin margen arriba la volanta pisa el cuerpo",
        )

    def test_la_estimacion_no_aparece_en_el_pdf(self):
        """Las páginas de propuesta no llevan ni horas ni precios."""
        linea = self._add_line(
            self.app_contabilidad, "apps", "<p>Contabilidad.</p>", cantidad=137
        )
        linea.name = "Reservado: horas de ajuste no declaradas"
        self.order.action_generate_order_lines()

        html = self._render_front(self.order)

        self.assertIn("Contabilidad", html)
        self.assertNotIn("137", html, "No pueden figurar las horas estimadas")
        self.assertNotIn("50,00", html, "No pueden figurar los precios")
        self.assertNotIn(
            "Reservado", html, "La descripción interna no se muestra"
        )

    def test_secciones_vacias_no_se_imprimen(self):
        """Una sección sin recuadros escritos no genera página."""
        orden = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "proposal_enabled": True,
            "proposal_company": "<p>Solo contexto.</p>",
        })

        self.assertIn("PARTE DE TU NEGOCIO", self._render_seccion("context", orden))
        for clave in ("scope", "implementation"):
            self.assertNotIn(
                "pp-sheet", self._render_seccion(clave, orden),
                "La sección %s no tiene contenido: no genera página" % clave,
            )

    def test_articulo_tiene_url_absoluta_con_token(self):
        """El enlace del artículo sirve desde el papel."""
        articulo = self.env["primate.proposal.article"].create({
            "name": "Cómo trabajamos",
            "body": "<p>Contenido.</p>",
        })
        articulo._portal_ensure_token()

        url = self.order._get_proposal_article_url(articulo)

        self.assertTrue(url.startswith("http"), "Tiene que ser absoluta")
        self.assertIn("access_token=", url)
        self.assertIn(str(articulo.id), url)

    # ------------------------------------------------------------------
    # Fondo de marca en las hojas de la cotizacion
    # ------------------------------------------------------------------

    def _pdf_de_prueba(self, paginas=2):
        """PDF A4 vacio, para probar el estampado sin invocar wkhtmltopdf."""
        escritor = PdfWriter()
        for _ in range(paginas):
            escritor.add_blank_page(width=595, height=842)
        flujo = io.BytesIO()
        escritor.write(flujo)
        return flujo.getvalue()

    def test_fondo_se_aplica_a_todas_las_hojas(self):
        """El patrón va debajo de cada página, sin agregar ni quitar ninguna."""
        original = self._pdf_de_prueba(paginas=3)
        con_fondo = self.env["ir.actions.report"]._apply_sheet_background(original)

        lector = PdfReader(io.BytesIO(con_fondo))
        self.assertEqual(len(lector.pages), 3)
        self.assertGreater(
            len(con_fondo), len(original),
            "Si no pesa más, el patrón no se dibujó.",
        )
        for pagina in lector.pages:
            recursos = pagina.get("/Resources", {})
            self.assertTrue(
                recursos.get("/XObject"),
                "La hoja tendría que llevar la imagen del patrón.",
            )

    def test_fondo_respeta_el_tamano_de_la_hoja(self):
        """El patrón se ajusta a la hoja: no la agranda ni la recorta."""
        original = self._pdf_de_prueba(paginas=1)
        con_fondo = self.env["ir.actions.report"]._apply_sheet_background(original)

        pagina = PdfReader(io.BytesIO(con_fondo)).pages[0]
        self.assertAlmostEqual(float(pagina.mediabox.width), 595, places=1)
        self.assertAlmostEqual(float(pagina.mediabox.height), 842, places=1)

    def test_pdf_vacio_no_rompe(self):
        """Un PDF sin páginas se devuelve tal cual, sin reventar."""
        escritor = PdfWriter()
        flujo = io.BytesIO()
        escritor.write(flujo)
        vacio = flujo.getvalue()
        self.assertEqual(
            self.env["ir.actions.report"]._apply_sheet_background(vacio), vacio
        )

    # ------------------------------------------------------------------
    # Pie de pagina con el sitio
    # ------------------------------------------------------------------

    def test_volanta_se_estampa_en_las_hojas_de_su_seccion(self):
        """Cada hoja recibe la volanta de la sección a la que pertenece."""
        original = self._pdf_de_prueba(paginas=4)
        volantas = [None, "01 - CONTEXTO", "01 - CONTEXTO", "02 - ALCANCE"]

        estampado = self.env["ir.actions.report"]._stamp_section_kickers(
            original, volantas
        )

        lector = PdfReader(io.BytesIO(estampado))
        self.assertEqual(len(lector.pages), 4, "No tiene que cambiar el paginado.")
        textos = [(p.extract_text() or "") for p in lector.pages]
        self.assertNotIn("CONTEXTO", textos[0], "La portada va sin volanta")
        self.assertIn("01 - CONTEXTO", textos[1])
        self.assertIn("01 - CONTEXTO", textos[2])
        self.assertIn("02 - ALCANCE", textos[3])

    def test_volanta_de_mas_no_rompe_el_pdf(self):
        """Más hojas que volantas: las que sobran quedan sin estampar."""
        original = self._pdf_de_prueba(paginas=3)

        estampado = self.env["ir.actions.report"]._stamp_section_kickers(
            original, [None, "01 - CONTEXTO"]
        )

        lector = PdfReader(io.BytesIO(estampado))
        self.assertEqual(len(lector.pages), 3)
        self.assertNotIn("CONTEXTO", lector.pages[2].extract_text() or "")

    def test_sin_volantas_el_pdf_vuelve_igual(self):
        """Si ninguna hoja lleva volanta no hay nada que estampar."""
        original = self._pdf_de_prueba(paginas=2)
        self.assertEqual(
            self.env["ir.actions.report"]._stamp_section_kickers(
                original, [None, None]
            ),
            original,
        )

    def test_pie_en_todas_las_hojas(self):
        """El sitio se estampa en cada hoja, sin agregar ni quitar ninguna.

        El pie va sobre el PDF ya armado justamente para que quede parejo en
        las hojas de la propuesta y en las de la cotización estándar, que
        salen de dos reportes distintos.
        """
        original = self._pdf_de_prueba(paginas=3)
        con_pie = self.env["ir.actions.report"]._stamp_site_footer(
            original, "www.primate.uy"
        )

        lector = PdfReader(io.BytesIO(con_pie))
        self.assertEqual(len(lector.pages), 3, "No tiene que cambiar el paginado.")
        for numero, pagina in enumerate(lector.pages, 1):
            self.assertIn(
                "primate.uy", (pagina.extract_text() or ""),
                "A la hoja %d le falta el pie." % numero,
            )

    def test_pie_sin_sitio_no_toca_el_pdf(self):
        """Sin sitio no hay nada que escribir: el PDF vuelve tal cual."""
        original = self._pdf_de_prueba(paginas=1)
        self.assertEqual(
            self.env["ir.actions.report"]._stamp_site_footer(original, ""), original
        )

    def test_pie_en_pdf_vacio_no_rompe(self):
        """Un PDF sin páginas se devuelve tal cual, sin reventar."""
        escritor = PdfWriter()
        flujo = io.BytesIO()
        escritor.write(flujo)
        vacio = flujo.getvalue()
        self.assertEqual(
            self.env["ir.actions.report"]._stamp_site_footer(vacio, "www.primate.uy"),
            vacio,
        )

    def test_sitio_de_la_compania_sin_esquema(self):
        """Del sitio de la compañía sale el dominio pelado, con respaldo."""
        self.assertEqual(_sitio_de_compania_falsa("https://www.primate.uy/"),
                         "www.primate.uy")
        self.assertEqual(_sitio_de_compania_falsa("http://primate.uy"), "primate.uy")
        self.assertEqual(_sitio_de_compania_falsa("  "), SITIO_POR_DEFECTO)
        self.assertEqual(_sitio_de_compania_falsa(False), SITIO_POR_DEFECTO)


class _CompaniaFalsa:
    """Lo mínimo que ``_sitio_de`` le pide a una compañía: el campo website."""

    def __init__(self, website):
        self.website = website


def _sitio_de_compania_falsa(website):
    return _sitio_de(_CompaniaFalsa(website))
