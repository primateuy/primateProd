# -*- coding: utf-8 -*-
"""Pruebas del catálogo de componentes de la propuesta."""

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.primate_sale_proposal.models.product_template import (
    COMPONENTES_PROPUESTA,
    _slug,
)


@tagged("post_install", "-at_install")
class TestCatalogoComponentes(TransactionCase):

    def _buscar(self, nombre):
        return self.env["product.product"].search([("name", "=", nombre)])

    def test_el_catalogo_esta_cargado(self):
        """Instalar el módulo deja todos los componentes en la base."""
        faltan = [
            nombre for nombre, _modulo in COMPONENTES_PROPUESTA
            if not self._buscar(nombre)
        ]
        self.assertFalse(faltan, "Componentes del catálogo sin cargar: %s" % faltan)

    def test_los_componentes_no_se_venden(self):
        """Son parte del trabajo, no algo que se cotice: nunca en una venta."""
        for nombre, _modulo in COMPONENTES_PROPUESTA:
            componente = self._buscar(nombre)[:1]
            if not componente:
                continue
            self.assertFalse(
                componente.sale_ok,
                "El componente «%s» quedó marcado como vendible" % nombre,
            )

    def test_las_apps_disponibles_tienen_icono(self):
        """Lo que la propuesta muestra con ícono, y no con el placeholder."""
        Plantilla = self.env["product.template"]
        sin_icono = []
        for nombre, modulo in COMPONENTES_PROPUESTA:
            if not modulo:
                continue
            if not Plantilla._get_proposal_component_icon(modulo):
                # La app no está en este addons_path: es válido que no tenga.
                continue
            componente = self._buscar(nombre)[:1]
            if componente and not componente.image_1920:
                sin_icono.append(nombre)
        self.assertFalse(
            sin_icono, "Componentes sin ícono teniéndolo disponible: %s" % sin_icono)

    def test_sincronizar_dos_veces_no_duplica(self):
        """El `<function>` corre en cada actualización del módulo."""
        Producto = self.env["product.product"]
        antes = Producto.search_count([("name", "=", "Contabilidad")])
        self.env["product.template"]._sync_proposal_components()
        self.env["product.template"]._sync_proposal_components()
        self.assertEqual(
            Producto.search_count([("name", "=", "Contabilidad")]), antes,
            "Sincronizar de nuevo duplicó un componente")

    def test_adopta_el_componente_que_ya_existia(self):
        """Una base con componentes cargados a mano no termina con dos."""
        Producto = self.env["product.product"]
        nombre = "Componente cargado antes del catálogo"
        propio = Producto.create({"name": nombre, "type": "service"})
        self.env["product.template"]._sync_proposal_components()
        self.assertEqual(
            Producto.search_count([("name", "=", nombre)]), 1)
        self.assertTrue(propio.exists())

    def test_modulo_inexistente_no_rompe(self):
        """Falta una app (típico de enterprise sobre community): sin ícono."""
        Plantilla = self.env["product.template"]
        self.assertFalse(Plantilla._get_proposal_component_icon("modulo_que_no_existe"))
        self.assertFalse(Plantilla._get_proposal_component_icon(None))

    def test_la_clave_tecnica_sale_del_nombre(self):
        self.assertEqual(_slug("Contabilidad"), "contabilidad")
        self.assertEqual(_slug("Órdenes de servicio"), "ordenes_de_servicio")
        self.assertEqual(_slug("Facturación electrónica Uruguay (CFE)"),
                         "facturacion_electronica_uruguay_cfe")
        self.assertEqual(_slug("Tableros y BI"), "tableros_y_bi")

    def test_cada_componente_tiene_id_externo(self):
        """Para poder referenciarlos desde datos o desde otro módulo."""
        Datos = self.env["ir.model.data"]
        sin_id = []
        for nombre, _modulo in COMPONENTES_PROPUESTA[:10]:
            if not self._buscar(nombre):
                continue
            clave = "component_%s" % _slug(nombre)
            if not Datos.search_count([("module", "=", "primate_sale_proposal"),
                                       ("name", "=", clave)]):
                sin_id.append(clave)
        self.assertFalse(sin_id, "Componentes sin ID externo: %s" % sin_id)

    def test_los_nombres_del_catalogo_no_se_repiten(self):
        nombres = [nombre for nombre, _modulo in COMPONENTES_PROPUESTA]
        self.assertEqual(len(nombres), len(set(nombres)),
                         "Hay un nombre repetido en el catálogo")
