# -*- coding: utf-8 -*-
"""Lineas de estimacion interna.

El modelo se usa en dos lugares con los mismos campos: colgando de una
cotizacion (``sale.estimation.line``) y colgando de una plantilla de
cotizacion (``sale.order.template.estimation.line``), que funciona como
estimacion base que se copia al elegir la plantilla. Lo comun vive en un
mixin abstracto.

Los nombres son neutros a proposito: "componente" y "producto destino" en vez
de "modulo" y "perfil", para que el modulo sirva en cualquier rubro.
"""

from odoo import _, api, fields, models

TIPOS_DISPLAY = [
    ("line_section", "Sección"),
    ("line_note", "Nota"),
]


class SaleEstimationLineMixin(models.AbstractModel):
    _name = "sale.estimation.line.mixin"
    _description = "Campos comunes de las líneas de estimación"
    _order = "sequence, id"

    sequence = fields.Integer(string="Secuencia", default=10)
    display_type = fields.Selection(
        selection=TIPOS_DISPLAY,
        string="Tipo de línea",
        default=False,
        help="Las secciones y notas organizan la estimación pero no suman.",
    )
    component_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Componente",
        ondelete="restrict",
        index=True,
        help="Qué parte del trabajo representa la línea. Es opcional y su "
             "imagen se usa como ícono en la propuesta al cliente.",
    )
    name = fields.Text(
        string="Descripción interna",
        help="Para qué es la línea. No se muestra al cliente.",
    )
    target_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Producto destino",
        ondelete="restrict",
        index=True,
        help="Producto de la cotización al que suma esta línea.",
    )
    quantity = fields.Float(
        string="Cantidad",
        digits="Product Unit of Measure",
        default=1.0,
    )
    uom_id = fields.Many2one(
        comodel_name="uom.uom",
        string="Unidad",
        related="target_product_id.uom_id",
        readonly=True,
    )
    price_unit = fields.Float(
        string="Precio unitario",
        digits="Product Price",
    )
    price_subtotal = fields.Monetary(
        string="Subtotal",
        compute="_compute_price_subtotal",
        currency_field="currency_id",
        store=True,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        string="Moneda",
        compute="_compute_currency_id",
    )
    order_line_description = fields.Text(
        string="Texto para la línea de venta",
        help="Se agrega a la descripción de la línea de cotización destino. "
             "Dejalo vacío si la línea no aporta texto.",
    )

    @api.depends("quantity", "price_unit")
    def _compute_price_subtotal(self):
        for linea in self:
            linea.price_subtotal = linea.quantity * linea.price_unit

    def _compute_currency_id(self):
        """Cada modelo concreto sabe de donde sale su moneda."""
        for linea in self:
            linea.currency_id = linea._get_currency()

    def _get_currency(self):
        self.ensure_one()
        return self.env.company.currency_id

    def _get_pricelist_and_date(self):
        """Pricelist y fecha con las que se calcula el precio por defecto.

        :return: tupla (pricelist o recordset vacio, fecha o False)
        """
        self.ensure_one()
        return self.env["product.pricelist"], False

    @api.onchange("target_product_id")
    def _onchange_target_product_id(self):
        """Trae el precio de lista del producto destino."""
        for linea in self:
            if not linea.target_product_id:
                continue
            linea.price_unit = linea._get_default_price_unit()

    def _get_default_price_unit(self):
        """Precio de lista del producto destino segun la tarifa aplicable."""
        self.ensure_one()
        producto = self.target_product_id
        if not producto:
            return 0.0
        pricelist, fecha = self._get_pricelist_and_date()
        if not pricelist:
            return producto.list_price
        return pricelist._get_product_price(
            producto,
            quantity=self.quantity or 1.0,
            uom=producto.uom_id,
            date=fecha or fields.Date.context_today(self),
        )

    def _values_to_copy(self):
        """Valores de la linea que se copian entre plantilla y cotizacion."""
        self.ensure_one()
        return {
            "sequence": self.sequence,
            "display_type": self.display_type,
            "component_product_id": self.component_product_id.id,
            "name": self.name,
            "target_product_id": self.target_product_id.id,
            "quantity": self.quantity,
            "price_unit": self.price_unit,
            "order_line_description": self.order_line_description,
        }


class SaleEstimationLine(models.Model):
    _name = "sale.estimation.line"
    _inherit = ["sale.estimation.line.mixin"]
    _description = "Línea de estimación de la cotización"

    order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Cotización",
        required=True,
        ondelete="cascade",
        index=True,
        copy=False,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Compañía",
        related="order_id.company_id",
        store=True,
        index=True,
    )
    order_state = fields.Selection(
        related="order_id.state",
        string="Estado de la cotización",
    )

    def _get_currency(self):
        self.ensure_one()
        return self.order_id.currency_id or self.env.company.currency_id

    def _get_pricelist_and_date(self):
        self.ensure_one()
        orden = self.order_id
        return orden.pricelist_id, orden.date_order


class SaleOrderTemplateEstimationLine(models.Model):
    _name = "sale.order.template.estimation.line"
    _inherit = ["sale.estimation.line.mixin"]
    _description = "Línea de estimación de la plantilla de cotización"

    sale_order_template_id = fields.Many2one(
        comodel_name="sale.order.template",
        string="Plantilla de cotización",
        required=True,
        ondelete="cascade",
        index=True,
    )
