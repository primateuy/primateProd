# -*- coding: utf-8 -*-
"""Valores por defecto de la propuesta en la plantilla de cotizacion.

Los textos genericos de la agencia para la pagina 03 (las tres fases y los
proximos pasos) viven aca: se cargan una vez en la plantilla y cada cotizacion
que la use los trae ya escritos, listos para ajustar.
"""

from odoo import api, fields, models

from .sale_order import RECUADROS

# Campos de propuesta que se copian de la plantilla a la cotizacion.
CAMPOS_PROPUESTA = [f"proposal_{clave}" for clave, _titulo, _seccion in RECUADROS]
CAMPOS_ARTICULO = [f"{campo}_article_id" for campo in CAMPOS_PROPUESTA]


class SaleOrderTemplate(models.Model):
    _inherit = "sale.order.template"

    proposal_enabled = fields.Boolean(
        string="Generar propuesta",
        default=False,
        help="Las cotizaciones que usen esta plantilla arrancan con la "
             "propuesta activada.",
    )
    proposal_available = fields.Boolean(
        string="Propuesta habilitada en la compañía",
        compute="_compute_proposal_available",
    )

    @api.depends("company_id.sale_proposal_enabled")
    def _compute_proposal_available(self):
        """Una plantilla sin compañía sirve a todas: se resuelve contra la activa."""
        for plantilla in self:
            compania = plantilla.company_id or self.env.company
            plantilla.proposal_available = compania.sudo().sale_proposal_enabled

    proposal_company = fields.Html(string="Tu empresa", sanitize_attributes=False)
    proposal_situation = fields.Html(string="Situación actual", sanitize_attributes=False)
    proposal_priorities = fields.Html(
        string="Prioridades y resultados esperados", sanitize_attributes=False
    )
    proposal_apps_intro = fields.Html(
        string="Introducción a las aplicaciones", sanitize_attributes=False
    )
    proposal_processes = fields.Html(
        string="Procesos y funcionalidades", sanitize_attributes=False
    )
    proposal_integrations = fields.Html(
        string="Datos, integraciones y límites", sanitize_attributes=False
    )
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


class SaleOrder(models.Model):
    _inherit = "sale.order"

    @api.onchange("sale_order_template_id")
    def _onchange_sale_order_template_id(self):
        resultado = super()._onchange_sale_order_template_id()
        if self.sale_order_template_id:
            self._apply_proposal_template()
        return resultado

    def _apply_proposal_template(self):
        """Trae de la plantilla los textos de propuesta que estén cargados.

        Solo se copian los recuadros que la plantilla tiene escritos: asi una
        plantilla que solo define la pagina 03 no borra lo que ya se haya
        redactado para las paginas 01 y 02.
        """
        self.ensure_one()
        plantilla = self.sale_order_template_id
        self.proposal_enabled = plantilla.proposal_enabled
        for campo in CAMPOS_PROPUESTA + CAMPOS_ARTICULO:
            valor = plantilla[campo]
            if valor:
                self[campo] = valor
