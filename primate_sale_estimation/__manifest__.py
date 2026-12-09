# -*- coding: utf-8 -*-
{
    "name": "Estimación en la cotización",
    "version": "19.0.1.1.0",
    "summary": "Pestaña de estimación interna en la cotización, con generación "
               "de líneas de venta por producto destino",
    "description": """
Estimación en la cotización
===========================

Agrega una pestaña **Estimación** en la cotización donde se carga el detalle
interno del trabajo: qué componentes lo integran, cuánto de cada recurso lleva
cada uno y a qué producto de la cotización suma.

Reemplaza la planilla de cálculo donde se estima antes de cotizar:

* Cada línea de estimación indica un **componente** (opcional), una cantidad,
  un **producto destino** y un precio unitario.
* Un botón agrupa las líneas por producto destino y genera o actualiza las
  líneas de la cotización, sin tocar las que se cargaron a mano.
* La estimación es interna: nunca se muestra en el portal ni en los reportes
  al cliente.

Los nombres son neutros a propósito (componente, recurso, producto destino)
para que el módulo sirva igual en obra, eventos o servicios.
""",
    "author": "Primate",
    "website": "https://www.primate.uy",
    "category": "Sales/Sales",
    "license": "LGPL-3",
    "depends": ["sale_management"],
    "data": [
        "security/sale_estimation_groups.xml",
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/sale_estimation_line_views.xml",
        "views/sale_order_views.xml",
        "views/sale_order_template_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
