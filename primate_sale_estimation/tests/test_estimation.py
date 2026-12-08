# -*- coding: utf-8 -*-
"""Pruebas de la generacion de lineas de cotizacion desde la estimacion."""

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestSaleEstimation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Cliente de prueba"})
        Producto = cls.env["product.product"]
        cls.horas_senior = Producto.create({
            "name": "Horas senior",
            "type": "service",
            "list_price": 50.0,
            "description_sale": "Horas de perfil senior.",
        })
        cls.horas_junior = Producto.create({
            "name": "Horas junior",
            "type": "service",
            "list_price": 25.0,
        })
        cls.componente_crm = Producto.create({"name": "CRM", "type": "service"})
        cls.componente_stock = Producto.create({"name": "Inventario", "type": "service"})
        cls.order = cls.env["sale.order"].create({"partner_id": cls.partner.id})

    def _add_estimation_line(self, componente, destino, cantidad, precio, texto=None):
        return self.env["sale.estimation.line"].create({
            "order_id": self.order.id,
            "component_product_id": componente.id,
            "target_product_id": destino.id,
            "quantity": cantidad,
            "price_unit": precio,
            "order_line_description": texto,
        })

    def test_genera_una_linea_por_producto_destino(self):
        """Dos componentes que usan el mismo destino dan una sola linea."""
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)
        self._add_estimation_line(self.componente_stock, self.horas_senior, 6, 50)
        self._add_estimation_line(self.componente_stock, self.horas_junior, 8, 25)

        self.order.action_generate_order_lines()

        lineas = self.order.order_line
        self.assertEqual(len(lineas), 2, "Una línea por producto destino")
        senior = lineas.filtered(lambda l: l.product_id == self.horas_senior)
        self.assertEqual(senior.product_uom_qty, 16.0)
        self.assertEqual(senior.price_unit, 50.0)
        self.assertTrue(all(lineas.mapped("estimation_generated")))

    def test_regenerar_actualiza_sin_duplicar(self):
        """Regenerar no agrega lineas nuevas: actualiza las que ya estaban."""
        linea = self._add_estimation_line(
            self.componente_crm, self.horas_senior, 10, 50
        )
        self.order.action_generate_order_lines()
        primera = self.order.order_line
        self.assertEqual(len(primera), 1)

        linea.quantity = 20
        self.order.action_generate_order_lines()

        self.assertEqual(len(self.order.order_line), 1, "No se duplicó la línea")
        self.assertEqual(self.order.order_line, primera, "Es la misma línea")
        self.assertEqual(self.order.order_line.product_uom_qty, 20.0)

    def test_lineas_manuales_quedan_intactas(self):
        """Lo que se carga a mano no lo toca la regeneracion."""
        manual = self.env["sale.order.line"].create({
            "order_id": self.order.id,
            "product_id": self.horas_junior.id,
            "product_uom_qty": 3.0,
            "price_unit": 99.0,
            "name": "Línea cargada a mano",
        })
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)

        self.order.action_generate_order_lines()
        self.order.action_generate_order_lines()

        self.assertIn(manual, self.order.order_line)
        self.assertFalse(manual.estimation_generated)
        self.assertEqual(manual.product_uom_qty, 3.0)
        self.assertEqual(manual.price_unit, 99.0)
        self.assertEqual(manual.name, "Línea cargada a mano")

    def test_destino_sin_estimacion_se_elimina(self):
        """Si un destino se queda sin estimacion, su linea generada se borra."""
        linea_senior = self._add_estimation_line(
            self.componente_crm, self.horas_senior, 10, 50
        )
        self._add_estimation_line(self.componente_stock, self.horas_junior, 4, 25)
        self.order.action_generate_order_lines()
        self.assertEqual(len(self.order.order_line), 2)

        linea_senior.unlink()
        self.order.action_generate_order_lines()

        self.assertEqual(len(self.order.order_line), 1)
        self.assertEqual(self.order.order_line.product_id, self.horas_junior)

    def test_promedio_ponderado_cuando_hay_precios_distintos(self):
        """Precios distintos para un mismo destino dan promedio ponderado."""
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)
        self._add_estimation_line(self.componente_stock, self.horas_senior, 10, 70)

        self.order.action_generate_order_lines()

        linea = self.order.order_line
        self.assertEqual(linea.product_uom_qty, 20.0)
        self.assertAlmostEqual(linea.price_unit, 60.0, places=2)
        mensajes = self.order.message_ids.mapped("body")
        self.assertTrue(
            any("ponderado" in (cuerpo or "") for cuerpo in mensajes),
            "Tiene que avisar en el chatter",
        )

    def test_descripcion_no_lleva_horas(self):
        """La descripcion de la linea no revela el desglose de cantidades."""
        self._add_estimation_line(
            self.componente_crm, self.horas_senior, 120, 50,
            texto="Puesta en marcha de CRM y circuito de oportunidades.",
        )
        self.order.action_generate_order_lines()

        nombre = self.order.order_line.name
        self.assertIn("Horas senior", nombre)
        self.assertIn("Puesta en marcha de CRM", nombre)
        self.assertNotIn("120", nombre, "No puede figurar la cantidad de horas")

    def test_totales_de_la_pestana(self):
        """El total estimado suma los subtotales de las lineas."""
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)
        self._add_estimation_line(self.componente_stock, self.horas_junior, 8, 25)

        self.assertAlmostEqual(self.order.estimation_total, 700.0, places=2)
        self.assertIn("Horas senior", self.order.estimation_summary)

    def test_secciones_y_notas_no_suman(self):
        """Las lineas de seccion y nota no generan lineas de cotizacion."""
        self.env["sale.estimation.line"].create({
            "order_id": self.order.id,
            "display_type": "line_section",
            "name": "Implementación",
        })
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)

        self.order.action_generate_order_lines()

        self.assertEqual(len(self.order.order_line), 1)
        self.assertAlmostEqual(self.order.estimation_total, 500.0, places=2)

    def test_no_se_genera_con_la_orden_confirmada(self):
        """Confirmada la orden, la estimacion ya no genera lineas."""
        self._add_estimation_line(self.componente_crm, self.horas_senior, 10, 50)
        self.order.action_generate_order_lines()
        self.order.action_confirm()

        with self.assertRaises(UserError):
            self.order.action_generate_order_lines()

    def test_estimacion_se_copia_desde_la_plantilla(self):
        """Elegir una plantilla trae su estimacion base."""
        plantilla = self.env["sale.order.template"].create({
            "name": "Implementación estándar",
            "estimation_line_ids": [(0, 0, {
                "component_product_id": self.componente_crm.id,
                "target_product_id": self.horas_senior.id,
                "quantity": 40.0,
                "price_unit": 50.0,
            })],
        })
        orden = self.env["sale.order"].create({"partner_id": self.partner.id})
        orden.sale_order_template_id = plantilla
        orden._apply_estimation_template()

        self.assertEqual(len(orden.estimation_line_ids), 1)
        self.assertEqual(orden.estimation_line_ids.quantity, 40.0)
        self.assertEqual(
            orden.estimation_line_ids.component_product_id, self.componente_crm
        )

    # --- Disponibilidad por compania --------------------------------------

    def test_estimacion_disponible_segun_la_compania(self):
        """El flag es por compañía, no global: cada una decide por su cuenta.

        Sólo gobierna la vista — la estimación no es un dato que se le mande
        al cliente —, pero es lo que evita que la pestaña aparezca en una
        compañía que no la pidió.
        """
        otra = self.env["res.company"].create({"name": "Compañía sin estimación"})
        self.env.company.sale_estimation_enabled = True
        orden_otra = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "company_id": otra.id,
        })

        self.assertTrue(self.order.estimation_available)
        self.assertFalse(orden_otra.estimation_available)

    def test_plantilla_sin_compania_usa_la_activa(self):
        """Una plantilla sin compañía sirve a todas: manda la compañía activa."""
        self.env.company.sale_estimation_enabled = True
        plantilla = self.env["sale.order.template"].create({
            "name": "Plantilla sin compañía",
            "company_id": False,
        })

        self.assertTrue(plantilla.estimation_available)
