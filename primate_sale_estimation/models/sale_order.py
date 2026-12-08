# -*- coding: utf-8 -*-
"""La cotizacion con su pestaña de estimacion interna."""

import logging
from collections import OrderedDict

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero, format_amount

_logger = logging.getLogger(__name__)

ESTADOS_EDITABLES = ("draft", "sent")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    estimation_line_ids = fields.One2many(
        comodel_name="sale.estimation.line",
        inverse_name="order_id",
        string="Líneas de estimación",
        copy=True,
    )
    estimation_total = fields.Monetary(
        string="Total estimado",
        compute="_compute_estimation_totals",
        currency_field="currency_id",
    )
    estimation_summary = fields.Html(
        string="Resumen por producto destino",
        compute="_compute_estimation_totals",
        sanitize=False,
    )
    estimation_is_editable = fields.Boolean(
        string="Estimación editable",
        compute="_compute_estimation_is_editable",
    )
    estimation_available = fields.Boolean(
        string="Estimación habilitada en la compañía",
        compute="_compute_estimation_available",
    )

    @api.depends("company_id.sale_estimation_enabled")
    def _compute_estimation_available(self):
        """Lee el flag de la compañía con `sudo`.

        La compañía de la cotización no tiene por qué ser una de las del
        usuario que la mira (un vendedor multiempresa con una sola compañía
        activa), y la regla de registro de `res.company` filtra por eso. El
        flag no es un dato sensible: es si la función existe o no.
        """
        for orden in self:
            orden.estimation_available = (
                orden.company_id.sudo().sale_estimation_enabled
            )

    @api.depends("state")
    def _compute_estimation_is_editable(self):
        for orden in self:
            orden.estimation_is_editable = orden.state in ESTADOS_EDITABLES

    @api.depends(
        "estimation_line_ids.price_subtotal",
        "estimation_line_ids.quantity",
        "estimation_line_ids.target_product_id",
        "currency_id",
    )
    def _compute_estimation_totals(self):
        for orden in self:
            lineas = orden._get_computable_estimation_lines()
            orden.estimation_total = sum(lineas.mapped("price_subtotal"))
            orden.estimation_summary = orden._build_estimation_summary(lineas)

    def _get_computable_estimation_lines(self):
        """Lineas de estimacion que suman: ni secciones ni notas."""
        self.ensure_one()
        return self.estimation_line_ids.filtered(
            lambda linea: not linea.display_type and linea.target_product_id
        )

    def _build_estimation_summary(self, lineas):
        """Tabla HTML con cantidad y subtotal por producto destino."""
        self.ensure_one()
        if not lineas:
            return False
        por_producto = OrderedDict()
        for linea in lineas.sorted(lambda l: l.target_product_id.display_name):
            acumulado = por_producto.setdefault(
                linea.target_product_id,
                {"cantidad": 0.0, "subtotal": 0.0},
            )
            acumulado["cantidad"] += linea.quantity
            acumulado["subtotal"] += linea.price_subtotal

        filas = Markup().join(
            Markup(
                "<tr>"
                "<td>%s</td>"
                '<td class="text-end">%s %s</td>'
                '<td class="text-end">%s</td>'
                "</tr>"
            ) % (
                producto.display_name,
                "%.2f" % datos["cantidad"],
                producto.uom_id.name or "",
                format_amount(self.env, datos["subtotal"], self.currency_id),
            )
            for producto, datos in por_producto.items()
        )
        return Markup(
            '<table class="table table-sm o_estimation_summary">'
            "<thead><tr>"
            "<th>%s</th>"
            '<th class="text-end">%s</th>'
            '<th class="text-end">%s</th>'
            "</tr></thead><tbody>%s</tbody></table>"
        ) % (_("Producto destino"), _("Cantidad"), _("Subtotal"), filas)

    # ------------------------------------------------------------------
    # Generacion de lineas de cotizacion
    # ------------------------------------------------------------------

    def action_generate_order_lines(self):
        """Crea o actualiza una línea de cotización por producto destino."""
        for orden in self:
            orden._generate_order_lines_from_estimation()
        return True

    def _generate_order_lines_from_estimation(self):
        self.ensure_one()
        if self.state not in ESTADOS_EDITABLES:
            raise UserError(_(
                "Solo se pueden generar líneas mientras la cotización está en "
                "presupuesto o enviada. Esta cotización está en estado «%s».",
                dict(self._fields["state"].selection).get(self.state, self.state),
            ))

        agrupado = self._group_estimation_by_target()
        generadas = self.order_line.filtered("estimation_generated")
        por_producto = {linea.product_id: linea for linea in generadas}

        a_eliminar = self.env["sale.order.line"]
        mezcla_de_precios = []

        for producto, datos in agrupado.items():
            valores = self._prepare_generated_line_values(producto, datos)
            if datos["precios_distintos"]:
                mezcla_de_precios.append(producto)
            existente = por_producto.pop(producto, None)
            if existente:
                existente.write(valores)
            else:
                self.env["sale.order.line"].create(dict(
                    valores,
                    order_id=self.id,
                    product_id=producto.id,
                    estimation_generated=True,
                ))

        # Las generadas que ya no tienen estimacion detras se van.
        for sobrante in por_producto.values():
            a_eliminar |= sobrante
        if a_eliminar:
            a_eliminar.unlink()

        if mezcla_de_precios:
            self._warn_weighted_average(mezcla_de_precios)
        return True

    def _group_estimation_by_target(self):
        """Agrupa la estimacion por producto destino.

        :return: ``OrderedDict`` producto -> dict con cantidad, precio
            ponderado, textos de descripcion y si habia precios distintos.
        """
        self.ensure_one()
        precision = self.env["decimal.precision"].precision_get("Product Price")
        agrupado = OrderedDict()
        for linea in self._get_computable_estimation_lines():
            datos = agrupado.setdefault(linea.target_product_id, {
                "cantidad": 0.0,
                "importe": 0.0,
                "textos": [],
                "precios": set(),
            })
            datos["cantidad"] += linea.quantity
            datos["importe"] += linea.quantity * linea.price_unit
            datos["precios"].add(float_round_price(linea.price_unit, precision))
            texto = (linea.order_line_description or "").strip()
            if texto and texto not in datos["textos"]:
                datos["textos"].append(texto)

        for datos in agrupado.values():
            if float_is_zero(datos["cantidad"], precision_digits=precision):
                datos["precio_unitario"] = 0.0
            else:
                # Promedio ponderado: respeta que una misma hora valga
                # distinto segun el componente que la consume.
                datos["precio_unitario"] = datos["importe"] / datos["cantidad"]
            datos["precios_distintos"] = len(datos["precios"]) > 1
        return agrupado

    def _prepare_generated_line_values(self, producto, datos):
        """Valores de la ``sale.order.line`` generada para un producto destino.

        La descripcion es la del producto mas los textos aportados por las
        lineas de estimacion. **No** lleva el desglose de cantidades: el
        cliente no tiene por que ver cuantas horas hay detras.
        """
        self.ensure_one()
        idioma = self._get_lang()
        producto_traducido = producto.with_context(lang=idioma)
        partes = [producto_traducido.get_product_multiline_description_sale()]
        partes.extend(datos["textos"])
        return {
            "name": "\n".join(parte for parte in partes if parte),
            "product_uom_qty": datos["cantidad"],
            "price_unit": datos["precio_unitario"],
        }

    def _warn_weighted_average(self, productos):
        """Avisa en el chatter que hubo precios distintos para un destino."""
        self.ensure_one()
        nombres = ", ".join(producto.display_name for producto in productos)
        mensaje = _(
            "Se generaron líneas con <b>precio promedio ponderado</b> porque la "
            "estimación tenía precios unitarios distintos para un mismo "
            "producto destino: %s.",
            nombres,
        )
        self.message_post(body=mensaje)
        _logger.info(
            "Cotización %s: promedio ponderado aplicado en %s", self.name, nombres
        )

    def action_open_estimation_report(self):
        """Abre el reporte interno de estimación filtrado en esta cotización."""
        self.ensure_one()
        accion = self.env["ir.actions.act_window"]._for_xml_id(
            "primate_sale_estimation.action_sale_estimation_line_report"
        )
        accion["domain"] = [("order_id", "=", self.id)]
        accion["context"] = {"search_default_group_by_target": 1}
        return accion


def float_round_price(valor, precision):
    """Redondeo auxiliar para comparar precios unitarios entre si."""
    return round(valor, precision)
