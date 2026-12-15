# -*- coding: utf-8 -*-
"""La cotizacion como propuesta comercial.

Los recuadros de texto de la propuesta son campos ``Html`` con un ``Many2one``
opcional a un articulo. La lista ``RECUADROS`` describe cada uno una sola vez y
de ahi salen tanto los campos como el armado de las secciones, para no repetir
la misma estructura en el modelo, en la vista y en las plantillas.
"""

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.tools import format_date

# (clave, titulo del recuadro, seccion)
RECUADROS = [
    ("company", "Tu empresa", "context"),
    ("situation", "Situación actual", "context"),
    ("priorities", "Prioridades y resultados esperados", "context"),
    ("apps_intro", "Aplicaciones contempladas", "scope"),
    ("processes", "Procesos y funcionalidades", "scope"),
    ("integrations", "Datos, integraciones y límites", "scope"),
    ("phase_discovery", "Relevamiento y diseño", "implementation"),
    ("phase_setup", "Configuración y pruebas", "implementation"),
    ("phase_golive", "Capacitación y puesta en marcha", "implementation"),
    ("next_steps", "¿Qué necesitamos para avanzar?", "implementation"),
]

# Recuadros que ademas listan lineas de estimacion, y con que seccion.
RECUADROS_CON_LINEAS = {
    "apps_intro": "apps",
    "processes": "processes",
    "integrations": "integrations",
}

# Recuadros que no se dibujan como recuadro sino como el bloque de cierre
# centrado de la pagina, que es como los maqueto la agencia.
RECUADROS_DE_CIERRE = {"next_steps"}


class SaleOrder(models.Model):
    _inherit = "sale.order"

    proposal_enabled = fields.Boolean(
        string="Generar propuesta",
        default=False,
        copy=True,
        help="Si está apagado, la cotización se comporta como una cotización "
             "estándar de Odoo: ni el portal ni el PDF cambian.",
    )
    proposal_available = fields.Boolean(
        string="Propuesta habilitada en la compañía",
        compute="_compute_proposal_available",
    )

    @api.depends("company_id.sale_proposal_enabled")
    def _compute_proposal_available(self):
        """Lee el flag de la compañía con `sudo`.

        Este campo se evalúa también para un cliente del portal, que no tiene
        lectura sobre la compañía de la cotización. El flag no es un dato
        sensible: es si la función existe o no.
        """
        for orden in self:
            orden.proposal_available = orden.company_id.sudo().sale_proposal_enabled

    def _proposal_is_active(self):
        """Única respuesta a "¿esta cotización lleva propuesta?".

        Las dos condiciones tienen que viajar juntas a todos lados — el PDF,
        el portal y la vista —, así que vive en un solo método en vez de
        repetirse como un `and` en cada uno. Si no, una cotización vieja con
        ``proposal_enabled`` ya marcado seguiría generando la propuesta en una
        compañía que la tiene apagada.
        """
        self.ensure_one()
        return bool(self.proposal_enabled and self.proposal_available)

    # --- Recuadros de la pagina 01: contexto y objetivos ------------------
    proposal_company = fields.Html(string="Tu empresa", sanitize_attributes=False)
    proposal_situation = fields.Html(string="Situación actual", sanitize_attributes=False)
    proposal_priorities = fields.Html(
        string="Prioridades y resultados esperados", sanitize_attributes=False
    )

    # --- Recuadros de la pagina 02: solucion y alcance --------------------
    proposal_apps_intro = fields.Html(
        string="Introducción a las aplicaciones",
        sanitize_attributes=False,
        help="Opcional: el listado de aplicaciones se arma solo con las "
             "líneas de estimación marcadas para la propuesta.",
    )
    proposal_processes = fields.Html(
        string="Procesos y funcionalidades", sanitize_attributes=False
    )
    proposal_integrations = fields.Html(
        string="Datos, integraciones y límites", sanitize_attributes=False
    )

    # --- Recuadros de la pagina 03: implementacion ------------------------
    proposal_phase_discovery = fields.Html(
        string="Relevamiento y diseño", sanitize_attributes=False
    )
    proposal_phase_setup = fields.Html(
        string="Configuración y pruebas", sanitize_attributes=False
    )
    proposal_phase_golive = fields.Html(
        string="Capacitación y puesta en marcha", sanitize_attributes=False
    )
    proposal_next_steps = fields.Html(
        string="¿Qué necesitamos para avanzar?", sanitize_attributes=False
    )

    # --- Articulos enlazados ----------------------------------------------
    proposal_company_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Tu empresa", ondelete="set null"
    )
    proposal_situation_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Situación actual",
        ondelete="set null",
    )
    proposal_priorities_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Prioridades",
        ondelete="set null",
    )
    proposal_apps_intro_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Aplicaciones",
        ondelete="set null",
    )
    proposal_processes_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Procesos",
        ondelete="set null",
    )
    proposal_integrations_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Integraciones",
        ondelete="set null",
    )
    proposal_phase_discovery_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Relevamiento",
        ondelete="set null",
    )
    proposal_phase_setup_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Configuración",
        ondelete="set null",
    )
    proposal_phase_golive_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Puesta en marcha",
        ondelete="set null",
    )
    proposal_next_steps_article_id = fields.Many2one(
        "primate.proposal.article", string="Artículo de Próximos pasos",
        ondelete="set null",
    )

    # ------------------------------------------------------------------
    # Armado del contenido que consumen el portal y el PDF
    # ------------------------------------------------------------------

    def _get_proposal_lines(self, seccion):
        """Lineas de estimacion marcadas para una seccion de la propuesta."""
        self.ensure_one()
        return self.estimation_line_ids.filtered(
            lambda linea: (
                linea.show_in_proposal
                and linea.proposal_section == seccion
                and not linea.display_type
            )
        )

    def _get_proposal_apps(self):
        """Aplicaciones contempladas, deduplicadas por componente.

        Varias lineas de estimacion pueden referirse al mismo componente (por
        ejemplo Contabilidad con horas de senior y de junior): el cliente tiene
        que ver la aplicacion una sola vez.
        """
        self.ensure_one()
        apps = []
        vistos = self.env["product.product"]
        for linea in self._get_proposal_lines("apps"):
            componente = linea.component_product_id
            if componente and componente in vistos:
                # Si la primera aparicion no traia texto, se toma el de esta.
                for app in apps:
                    if app["component"] == componente and not app["description"]:
                        app["description"] = linea.proposal_description
                continue
            if componente:
                vistos |= componente
            apps.append({
                "component": componente,
                "name": componente.display_name if componente else (linea.name or ""),
                "description": linea.proposal_description,
            })
        return apps

    def _get_proposal_sections(self):
        """Estructura de las tres secciones, para portal y PDF.

        Devuelve una lista de diccionarios con todo lo que necesitan las
        plantillas, de modo que portal y PDF muestren exactamente lo mismo.
        """
        self.ensure_one()
        titulos = dict((clave, titulo) for clave, titulo, _seccion in RECUADROS)

        def recuadros_de(seccion):
            resultado = []
            for clave, titulo, seccion_recuadro in RECUADROS:
                if seccion_recuadro != seccion or clave in RECUADROS_DE_CIERRE:
                    continue
                cuerpo = self[f"proposal_{clave}"]
                articulo = self[f"proposal_{clave}_article_id"]
                seccion_lineas = RECUADROS_CON_LINEAS.get(clave)
                lineas = (
                    self._get_proposal_lines(seccion_lineas)
                    if seccion_lineas and seccion_lineas != "apps"
                    else self.env["sale.estimation.line"]
                )
                apps = self._get_proposal_apps() if clave == "apps_intro" else []
                if not (cuerpo or articulo or lineas or apps):
                    continue
                resultado.append({
                    "key": clave,
                    "title": titulos[clave],
                    "body": cuerpo,
                    "article": articulo,
                    "lines": lineas,
                    "apps": apps,
                })
            return resultado

        return [
            {
                "key": "context",
                "anchor": "proposal_context",
                # Color de la hoja en el PDF. Lo lee el reporte para pintarlo
                # por detras de cada pagina de la seccion.
                "sheet_bg": None,
                "kicker": _("01 - CONTEXTO Y OBJETIVOS"),
                "title_top": _("UNA PROPUESTA QUE"),
                "title_bottom": _("PARTE DE TU NEGOCIO"),
                "lead_html": Markup(_(
                    "Antes de definir una solución, buscamos comprender "
                    "<b>cómo</b> trabaja tu empresa y qué necesita mejorar."
                )),
                "footnote_title": None,
                "footnote": _(
                    "Este diagnóstico inicial orientará el diseño y las "
                    "prioridades del proyecto"
                ),
                "boxes": recuadros_de("context"),
            },
            {
                "key": "scope",
                "anchor": "proposal_scope",
                "sheet_bg": "#F2EBE2",  # la 02 va sobre crema, como la plantilla
                "kicker": _("02 - SOLUCIÓN Y ALCANCE"),
                "title_top": _("COMO PENSAMOS"),
                "title_bottom": _("ODOO PARA TU EMPRESA"),
                "lead_html": Markup(_(
                    "Seleccionamos las aplicaciones y funcionalidades que "
                    "aporten valor a los procesos relevados, sin incorporar "
                    "complejidad innecesaria."
                )),
                "footnote_title": None,
                "footnote": _(
                    "La definición final del alcance se valida conjuntamente "
                    "con el cliente"
                ),
                "boxes": recuadros_de("scope"),
            },
            {
                "key": "implementation",
                "anchor": "proposal_implementation",
                "sheet_bg": None,
                "kicker": _("03 - IMPLEMENTACIÓN Y PRÓXIMOS PASOS"),
                "title_top": _("UN PROYECTO QUE"),
                "title_bottom": _("CONSTRUIMOS JUNTOS"),
                "lead_html": Markup(_(
                    "Combinamos el conocimiento de tu equipo con nuestra "
                    "experiencia en Odoo para implementar una solución útil "
                    "y sostenible."
                )),
                # El cierre de la pagina 03 es editable por proyecto.
                "footnote_title": titulos["next_steps"],
                "footnote": self.proposal_next_steps,
                "boxes": recuadros_de("implementation"),
            },
        ]

    def _has_proposal_content(self):
        """Si hay algo que mostrar, mas alla del interruptor."""
        self.ensure_one()
        if not self._proposal_is_active():
            return False
        return any(seccion["boxes"] for seccion in self._get_proposal_sections())

    def _get_proposal_date_label(self):
        """Fecha de la portada, escrita en el idioma de la propuesta."""
        self.ensure_one()
        idioma = self._get_lang() or self.env.user.lang or "es_UY"
        return format_date(
            self.env,
            self.date_order,
            lang_code=idioma,
            date_format="d 'de' MMMM 'de' y",
        )

    def _get_proposal_article_url(self, articulo):
        """URL absoluta del articulo, con su token de acceso.

        Absoluta a proposito: en el PDF el enlace se lee y se escanea desde el
        papel, asi que una ruta relativa no sirve de nada.
        """
        self.ensure_one()
        if not articulo:
            return ""
        enlace = articulo._get_share_url()
        if enlace.startswith("/"):
            enlace = articulo.get_base_url() + enlace
        return enlace
