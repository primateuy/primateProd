# -*- coding: utf-8 -*-
{
    "name": "Propuesta comercial Primate",
    "version": "19.0.1.4.0",
    "summary": "Convierte la cotización en la propuesta comercial de Primate, "
               "navegable en el portal y descargable en PDF",
    "description": """
Propuesta comercial Primate
===========================

Cuando una cotización tiene la propuesta activada:

* El **portal** del cliente muestra, antes del detalle económico, las
  secciones de contexto, solución e implementación, con la navegación lateral
  de Odoo. La firma y el pago siguen siendo los nativos.
* El **PDF** de la cotización incorpora la propuesta con el diseño de la
  agencia: portada, las tres páginas de contenido y la cotización estándar de
  Odoo (con la firma, si ya está firmada). Todas las hojas llevan al pie el
  sitio de la compañía, y las de la propuesta la volanta de su sección, por
  largo que sea el contenido: un recuadro que no entra en una hoja se parte
  sin que nada le quede encima.

El contenido de las secciones sale de los recuadros de texto de la pestaña
**Propuesta** y de las líneas de estimación marcadas para mostrar al cliente.
Nunca se muestran horas ni precios en las secciones de propuesta.

Los recuadros pueden enlazar **artículos**, que son páginas publicadas en el
portal con el mismo estilo: reemplazan a Knowledge, que es de Enterprise.

Trae además el **catálogo de componentes**: los productos que las líneas de
estimación usan para decirle al cliente qué aplicación de Odoo o qué servicio
de implementación hay detrás de cada parte del trabajo, con el ícono de la app
correspondiente. Es genérico y se reutiliza entre clientes.
""",
    "author": "Primate",
    "website": "https://www.primate.uy",
    "category": "Sales/Sales",
    "license": "LGPL-3",
    "depends": [
        "primate_sale_estimation",
        "sale_management",
        "portal",
    ],
    "data": [
        "security/sale_proposal_groups.xml",
        "data/proposal_components.xml",
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "report/paperformat.xml",
        "report/proposal_reports.xml",
        "report/proposal_templates.xml",
        "views/proposal_article_views.xml",
        "views/sale_order_views.xml",
        "views/sale_order_template_views.xml",
        "views/proposal_article_portal_templates.xml",
        "views/sale_portal_templates.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "primate_sale_proposal/static/src/scss/proposal_portal.scss",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
