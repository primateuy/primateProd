# -*- coding: utf-8 -*-
"""Disponibilidad de la propuesta, compania por compania.

Importa mas aca que en la estimacion: la propuesta trae el arte de la agencia
de Primate (la portada, el patron de bananas, el badge del encabezado). Una
compania que la prenda sin querer manda al cliente un PDF con la marca
equivocada, asi que arranca apagada en todas.
"""

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sale_proposal_enabled = fields.Boolean(
        string="Propuesta comercial en la cotización",
        default=False,
        help="Si está apagado, las cotizaciones de esta compañía se comportan "
             "como cotizaciones estándar de Odoo: ni el portal ni el PDF "
             "cambian, aunque una cotización tenga la propuesta activada.",
    )
