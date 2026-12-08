# -*- coding: utf-8 -*-
"""La propuesta en Ventas > Ajustes."""

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sale_proposal_enabled = fields.Boolean(
        related="company_id.sale_proposal_enabled",
        readonly=False,
    )
