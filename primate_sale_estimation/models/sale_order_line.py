# -*- coding: utf-8 -*-
"""Marca de las lineas de cotizacion generadas desde la estimacion."""

from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    estimation_generated = fields.Boolean(
        string="Generada desde la estimación",
        default=False,
        copy=False,
        index=True,
        help="Si está marcada, el botón «Generar / actualizar líneas de "
             "cotización» la vuelve a calcular. Las líneas cargadas a mano "
             "nunca se tocan.",
    )
