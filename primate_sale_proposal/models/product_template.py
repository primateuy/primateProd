# -*- coding: utf-8 -*-
"""Catalogo de componentes de la propuesta.

Un **componente** es la parte del trabajo que representa una linea de
estimacion. En la propuesta al cliente es lo que se ve: el nombre y el icono
de cada aplicacion contemplada, y el titulo de cada proceso o integracion.

La regla del catalogo es que un componente sea **una aplicacion de Odoo o un
servicio de implementacion**, nunca algo propio de un cliente. «Maestros de
ascensores» no es un componente: es *Contactos*, y lo que ese cliente hace
ahi se cuenta en el texto de la propuesta. Asi el mismo catalogo sirve para
todos los clientes y los iconos salen de las apps de Odoo.

El catalogo vive aca y no en ``primate_sale_estimation`` porque ese modulo es
neutro de rubro a proposito: sirve igual en obra, eventos o servicios, donde
«las apps de Odoo» no significan nada.
"""

import base64
import logging
import os

from odoo import api, models
from odoo.modules.module import get_module_path

_logger = logging.getLogger(__name__)

# (nombre, modulo de Odoo del que sale el icono)
# Si el modulo es None, el componente va sin icono y la propuesta usa el
# placeholder. Se agregan componentes nuevos aca; los que ya existen en la
# base no se tocan nunca.
COMPONENTES_PROPUESTA = [
    # --- Aplicaciones de Odoo --------------------------------------------
    ("CRM", "crm"),
    ("Ventas", "sale_management"),
    ("Compras", "purchase"),
    ("Inventario", "stock"),
    ("Fabricación", "mrp"),
    ("Contabilidad", "account"),
    ("Punto de Venta", "point_of_sale"),
    ("Sitio web", "website"),
    ("Órdenes de servicio", "industry_fsm"),
    ("Bancos y conciliación", "account"),
    ("Contactos", "contacts"),
    ("Empleados", "hr"),
    ("Asistencias", "hr_attendance"),
    ("Nómina", "hr_payroll"),
    ("Planificación", "planning"),
    ("Documentos", "documents"),
    ("Calidad", "quality_control"),
    ("Aprobaciones", "approvals"),
    ("Proyecto", "project"),
    ("Suscripciones", "sale_subscription"),
    ("Tableros y BI", "spreadsheet_dashboard"),

    # --- Localización y facturación electrónica --------------------------
    ("Contabilidad Uruguay", "account"),
    ("Facturación electrónica Uruguay (CFE)", "account"),
    ("Contabilidad bimonetaria", "account"),

    # --- Servicios de implementación -------------------------------------
    ("Gestión del proyecto", "project"),
    ("Relevamiento y diseño", None),
    ("Migración de datos maestros", None),
    ("Capacitación y puesta en marcha", None),
    ("Ambientes e infraestructura", None),
    ("Usuarios, roles y permisos", None),
    ("QA y pruebas", None),
    ("Salida a producción", None),
    ("Reportería y análisis", None),
    ("Integraciones", None),
    ("Importación de datos", None),
    ("Auditoría y seguridad", None),
    ("Módulos de comunidad (OCA)", "board"),
    ("Contingencia", None),
]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    # ------------------------------------------------------------------
    # Catalogo de componentes
    # ------------------------------------------------------------------

    @api.model
    def _get_proposal_component_icon(self, modulo):
        """Icono de una app de Odoo, o False si no esta disponible.

        Se busca en el ``addons_path`` de esta instalacion, no en una ruta
        fija, para que funcione igual en local y en producción. Si la app no
        está (tipico con enterprise sobre una base community), el componente
        queda sin imagen y la propuesta usa el placeholder: no es motivo para
        que falle la instalación.
        """
        if not modulo:
            return False
        try:
            ruta_modulo = get_module_path(modulo, display_warning=False)
        except Exception:  # noqa: BLE001 - cualquier fallo es "no está"
            ruta_modulo = None
        if not ruta_modulo:
            return False
        ruta = os.path.join(ruta_modulo, "static", "description", "icon.png")
        if not os.path.exists(ruta):
            return False
        with open(ruta, "rb") as archivo:
            return base64.b64encode(archivo.read())

    @api.model
    def _sync_proposal_components(self):
        """Deja el catálogo de componentes al día. Idempotente.

        La llama un ``<function>`` de ``data/proposal_components.xml``, así
        que corre en cada instalación y en cada actualización del módulo.

        * Si el componente no existe, lo crea en la compañía activa.
        * Si ya existe **por nombre**, lo adopta en vez de duplicarlo: no le
          toca ni el nombre ni la compañía, solo le completa el ícono si le
          falta. Eso respeta los componentes cargados a mano antes de que
          este catálogo existiera.
        * Le asigna un ``ir.model.data`` para poder referenciarlo después.
        """
        Producto = self.env["product.product"]
        Datos = self.env["ir.model.data"]
        creados = adoptados = con_icono = 0

        for nombre, modulo in COMPONENTES_PROPUESTA:
            imagen = self._get_proposal_component_icon(modulo)
            producto = Producto.search([("name", "=", nombre)], limit=1)

            if producto:
                adoptados += 1
                if imagen and not producto.image_1920:
                    producto.image_1920 = imagen
                    con_icono += 1
            else:
                valores = {
                    "name": nombre,
                    "type": "service",
                    "sale_ok": False,
                    "purchase_ok": False,
                    "list_price": 0.0,
                    "company_id": self.env.company.id,
                }
                if imagen:
                    valores["image_1920"] = imagen
                producto = Producto.create(valores)
                creados += 1

            self._ensure_proposal_component_xmlid(Datos, producto, nombre)

        _logger.info(
            "Catálogo de componentes: %s creados, %s ya existían "
            "(%s con el ícono agregado)",
            creados, adoptados, con_icono,
        )
        return True

    @api.model
    def _ensure_proposal_component_xmlid(self, Datos, producto, nombre):
        """ID externo estable para el componente, si todavía no tiene uno."""
        clave = "component_%s" % _slug(nombre)
        ya_tiene = Datos.search_count([
            ("module", "=", "primate_sale_proposal"),
            ("name", "=", clave),
        ])
        if ya_tiene:
            return
        apunta_a_otro = Datos.search_count([
            ("model", "=", "product.product"),
            ("res_id", "=", producto.id),
            ("module", "=", "primate_sale_proposal"),
        ])
        if apunta_a_otro:
            return
        Datos.create({
            "module": "primate_sale_proposal",
            "name": clave,
            "model": "product.product",
            "res_id": producto.id,
            "noupdate": True,
        })


def _slug(texto):
    """Clave técnica a partir del nombre visible del componente."""
    reemplazos = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n",
        "Á": "a", "É": "e", "Í": "i", "Ó": "o", "Ú": "u", "Ñ": "n",
    }
    limpio = "".join(reemplazos.get(caracter, caracter) for caracter in texto)
    limpio = "".join(
        caracter if caracter.isalnum() else "_" for caracter in limpio.lower()
    )
    while "__" in limpio:
        limpio = limpio.replace("__", "_")
    return limpio.strip("_")
