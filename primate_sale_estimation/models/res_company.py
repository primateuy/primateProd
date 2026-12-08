# -*- coding: utf-8 -*-
"""Disponibilidad de la estimacion, compania por compania.

El flag va en `res.company` y no en `ir.config_parameter` a proposito: los
parametros de sistema son globales y aca lo que hace falta es justamente que
una compania del mismo entorno lo tenga apagado mientras otra lo usa.
"""

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sale_estimation_enabled = fields.Boolean(
        string="Estimación en la cotización",
        default=False,
        help="Si está apagado, las cotizaciones de esta compañía no muestran "
             "la pestaña de estimación.",
    )
