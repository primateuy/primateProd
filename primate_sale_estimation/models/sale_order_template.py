# -*- coding: utf-8 -*-
"""Estimacion base en la plantilla de cotizacion.

Una plantilla "Implementacion estandar" trae su estimacion cargada; al elegir
la plantilla en una cotizacion, esas lineas se copian.

Se copia con un ``@api.onchange``, que es como ``sale_management`` copia las
lineas de venta de la plantilla en Odoo 19. Para cargas programaticas existe
``_apply_estimation_template()``, que hace lo mismo sin depender del onchange.
"""

from odoo import api, fields, models


class SaleOrderTemplate(models.Model):
    _inherit = "sale.order.template"

    estimation_line_ids = fields.One2many(
        comodel_name="sale.order.template.estimation.line",
        inverse_name="sale_order_template_id",
        string="Líneas de estimación",
        copy=True,
    )
    estimation_available = fields.Boolean(
        string="Estimación habilitada en la compañía",
        compute="_compute_estimation_available",
    )

    @api.depends("company_id.sale_estimation_enabled")
    def _compute_estimation_available(self):
        """Igual que en la cotización, pero la plantilla puede no tener compañía.

        Una plantilla sin compañía sirve a todas, así que se resuelve contra la
        compañía activa del usuario que la está mirando.
        """
        for plantilla in self:
            compania = plantilla.company_id or self.env.company
            plantilla.estimation_available = (
                compania.sudo().sale_estimation_enabled
            )


class SaleOrder(models.Model):
    _inherit = "sale.order"

    @api.onchange("sale_order_template_id")
    def _onchange_sale_order_template_id(self):
        resultado = super()._onchange_sale_order_template_id()
        if self.sale_order_template_id:
            self._apply_estimation_template()
        return resultado

    def _apply_estimation_template(self):
        """Reemplaza la estimacion de la cotizacion por la de su plantilla.

        El precio unitario se recalcula contra la tarifa de esta cotizacion:
        el que trae la plantilla puede ser de otra moneda u otra lista.
        """
        self.ensure_one()
        plantilla = self.sale_order_template_id
        if not plantilla.estimation_line_ids:
            return

        comandos = [fields.Command.clear()]
        for linea in plantilla.estimation_line_ids:
            comandos.append(fields.Command.create(linea._values_to_copy()))
        self.estimation_line_ids = comandos

        for linea in self.estimation_line_ids:
            if linea.target_product_id:
                linea.price_unit = linea._get_default_price_unit()
