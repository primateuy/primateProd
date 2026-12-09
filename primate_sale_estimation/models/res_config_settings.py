# -*- coding: utf-8 -*-
"""La estimacion en Ventas > Ajustes."""

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sale_estimation_enabled = fields.Boolean(
        related="company_id.sale_estimation_enabled",
        readonly=False,
    )
