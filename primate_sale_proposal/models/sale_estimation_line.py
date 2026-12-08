# -*- coding: utf-8 -*-
"""Campos de propuesta sobre las lineas de estimacion.

Viven aca y no en ``primate_sale_estimation`` para que ese modulo no sepa nada
de propuestas: sirve igual en un rubro que no las use.
"""

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

SECCIONES_PROPUESTA = [
    ("apps", "Aplicaciones contempladas"),
    ("processes", "Procesos y funcionalidades"),
    ("integrations", "Datos, integraciones y límites"),
]


class SaleEstimationLineMixin(models.AbstractModel):
    _inherit = "sale.estimation.line.mixin"

    show_in_proposal = fields.Boolean(
        string="Mostrar en la propuesta",
        default=False,
        help="Si está marcada, la línea aparece en la propuesta al cliente. "
             "Nunca se muestran las horas ni el precio.",
    )
    proposal_section = fields.Selection(
        selection=SECCIONES_PROPUESTA,
        string="Sección de la propuesta",
    )
    proposal_description = fields.Html(
        string="Texto para el cliente",
        sanitize_attributes=False,
        help="Lo que lee el cliente sobre esta línea en la propuesta.",
    )

    @api.constrains("show_in_proposal", "proposal_section")
    def _check_proposal_section(self):
        for linea in self:
            if linea.show_in_proposal and not linea.proposal_section:
                raise ValidationError(_(
                    "Indicá en qué sección de la propuesta va la línea «%s».",
                    linea.name or linea.component_product_id.display_name or "",
                ))

    @api.onchange("show_in_proposal")
    def _onchange_show_in_proposal(self):
        """Propone la seccion mas habitual al marcar la linea."""
        for linea in self:
            if linea.show_in_proposal and not linea.proposal_section:
                linea.proposal_section = "apps"

    def _values_to_copy(self):
        valores = super()._values_to_copy()
        valores.update({
            "show_in_proposal": self.show_in_proposal,
            "proposal_section": self.proposal_section,
            "proposal_description": self.proposal_description,
        })
        return valores
