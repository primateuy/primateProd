# -*- coding: utf-8 -*-
"""Carga la propuesta de ejemplo para FUGRAN en la base local.

NO es parte de los modulos: son datos de demostracion para esta base. Se
ejecuta con el shell de Odoo:

    cd ~/Desktop/Odoo/shared/odoo/community-19.0
    ../../clients/primate-innobyt/.venv/bin/python odoo-bin shell \\
        --config ../../clients/primate-innobyt/primate-innobyt.conf \\
        --no-http < ../../clients/primate-innobyt/primateuy/primateProd/scripts/load_fugran_demo.py

Es idempotente: se puede volver a correr y actualiza en vez de duplicar.

Los datos de FUGRAN salen de la reunion exploratoria del 2026-11-20 y de la
estimacion acordada con Diego el 2026-11-28 (1.180 horas, USD 50.000).
"""

import base64
import logging
import os

_logger = logging.getLogger("load_fugran_demo")

# `env` lo inyecta `odoo-bin shell`.
try:
    env  # noqa: F821
except NameError:  # pragma: no cover - solo pasa si se importa suelto
    raise SystemExit("Este script se corre con `odoo-bin shell`.")

RUTA_COMMUNITY = "/Users/diegogarciacelay/Desktop/Odoo/shared/odoo/community-19.0/addons"
RUTA_ENTERPRISE = "/Users/diegogarciacelay/Desktop/Odoo/shared/odoo/enterprise-19.0"

TARIFAS = {
    "senior": 50.0,
    "junior": 25.0,
    "desarrollo": 50.0,
    "funcional": 50.0,
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def icono(modulo, enterprise=False):
    """Lee el icono de una app de Odoo del codigo fuente local."""
    base = RUTA_ENTERPRISE if enterprise else RUTA_COMMUNITY
    ruta = os.path.join(base, modulo, "static", "description", "icon.png")
    if not os.path.exists(ruta):
        _logger.warning("No se encontró el ícono de %s", modulo)
        return False
    with open(ruta, "rb") as archivo:
        return base64.b64encode(archivo.read())


def upsert(modelo, dominio, valores):
    """Crea o actualiza un registro, para que el script sea idempotente."""
    registro = env[modelo].search(dominio, limit=1)
    if registro:
        registro.write(valores)
    else:
        registro = env[modelo].create(valores)
    return registro


def producto_componente(nombre, modulo=None, enterprise=False):
    """Producto que representa un componente del trabajo (no se vende)."""
    valores = {
        "name": nombre,
        "type": "service",
        "sale_ok": False,
        "purchase_ok": False,
        "list_price": 0.0,
    }
    imagen = icono(modulo, enterprise) if modulo else False
    if imagen:
        valores["image_1920"] = imagen
    return upsert("product.product", [("name", "=", nombre)], valores)


def producto_destino(nombre, precio, uom_horas):
    return upsert("product.product", [("name", "=", nombre)], {
        "name": nombre,
        "type": "service",
        "sale_ok": True,
        "purchase_ok": False,
        "list_price": precio,
        "uom_id": uom_horas.id,
        "invoice_policy": "delivery",
    })


# ---------------------------------------------------------------------------
# 1. Unidad de medida y moneda
# ---------------------------------------------------------------------------

uom_horas = env.ref("uom.product_uom_hour", raise_if_not_found=False)
if not uom_horas:
    uom_horas = env["uom.uom"].search([("name", "ilike", "hora")], limit=1)
_logger.info("Unidad de horas: %s", uom_horas.display_name)

usd = env.ref("base.USD")
if not usd.active:
    usd.active = True

tarifa_usd = upsert("product.pricelist", [("name", "=", "Propuestas en USD")], {
    "name": "Propuestas en USD",
    "currency_id": usd.id,
})

# ---------------------------------------------------------------------------
# 2. Productos destino (los perfiles que se facturan)
# ---------------------------------------------------------------------------

destinos = {
    "senior": producto_destino(
        "Horas senior implementación", TARIFAS["senior"], uom_horas
    ),
    "junior": producto_destino(
        "Horas junior implementación", TARIFAS["junior"], uom_horas
    ),
    "desarrollo": producto_destino(
        "Horas desarrollo", TARIFAS["desarrollo"], uom_horas
    ),
    "funcional": producto_destino(
        "Horas funcional", TARIFAS["funcional"], uom_horas
    ),
}
for clave, producto in destinos.items():
    producto.description_sale = {
        "senior": "Dirección funcional y decisiones de diseño de la solución.",
        "junior": "Configuración asistida, carga de datos y apoyo a los usuarios.",
        "desarrollo": "Desarrollo a medida sobre Odoo y pruebas asociadas.",
        "funcional": "Análisis, configuración y validación de los circuitos.",
    }[clave]

# ---------------------------------------------------------------------------
# 3. Productos componente
# ---------------------------------------------------------------------------

# Catalogo generico de aplicaciones de Odoo
APLICACIONES = [
    ("CRM", "crm", False),
    ("Ventas", "sale_management", False),
    ("Compras", "purchase", False),
    ("Inventario", "stock", False),
    ("Fabricación", "mrp", False),
    ("Contabilidad", "account", False),
    ("Punto de Venta", "point_of_sale", False),
    ("Sitio web", "website", False),
    ("Órdenes de servicio", "industry_fsm", True),
]
componentes = {
    nombre: producto_componente(nombre, modulo, ent)
    for nombre, modulo, ent in APLICACIONES
}

# Componentes que no son una app: desarrollos y trabajo de proyecto
for nombre in [
    "Contabilidad Uruguay",
    "Contabilidad Paraguay",
    "Bancos y conciliación",
    "Facturación electrónica Uruguay (CFE)",
    "Facturación electrónica Paraguay (SIFEN)",
    "Contabilidad bimonetaria",
    "Migración de datos maestros",
    "Relevamiento y diseño",
    "Capacitación y puesta en marcha",
    "Gestión del proyecto",
]:
    componentes[nombre] = producto_componente(nombre)

# Las dos contabilidades usan el icono de Contabilidad
for nombre in ("Contabilidad Uruguay", "Contabilidad Paraguay", "Bancos y conciliación"):
    componentes[nombre].image_1920 = icono("account")
componentes["Órdenes de servicio"].image_1920 = icono("industry_fsm", enterprise=True)

_logger.info("Componentes: %s", len(componentes))

# ---------------------------------------------------------------------------
# 4. Artículo de propuesta
# ---------------------------------------------------------------------------

articulo_metodologia = upsert(
    "primate.proposal.article",
    [("name", "=", "Cómo trabajamos una implementación")],
    {
        "name": "Cómo trabajamos una implementación",
        "summary": "Las tres etapas del proyecto, qué hace cada parte y cómo "
                   "se valida el avance.",
        "body": """
<p>Una implementación de Odoo con Primate avanza en tres etapas, con puntos de
validación al cierre de cada una.</p>

<h2>Relevamiento y diseño</h2>
<p>Trabajamos con los referentes de cada área para entender los circuitos tal
como funcionan hoy y definir cómo van a quedar en Odoo. El resultado es un
documento de diseño funcional que se valida antes de configurar nada.</p>

<h2>Configuración y pruebas</h2>
<p>Preparamos el ambiente de prueba con la configuración acordada y los datos
maestros migrados. Los referentes recorren sus circuitos completos sobre ese
ambiente, con casos reales, y lo que surge se ajusta ahí mismo.</p>

<h2>Capacitación y puesta en marcha</h2>
<p>Capacitamos a los usuarios sobre el ambiente ya validado y acompañamos la
puesta en marcha con los equipos operando. El ambiente de prueba se mantiene
disponible después del arranque para seguir probando mejoras sin tocar
producción.</p>

<h2>Qué necesitamos del equipo del cliente</h2>
<p>Un referente por área con capacidad de decidir sobre su circuito, y las
definiciones de negocio que solo el cliente puede dar. El resto del trabajo
queda de nuestro lado.</p>
""",
    },
)
articulo_metodologia._portal_ensure_token()

# ---------------------------------------------------------------------------
# 5. Plantilla de cotización
# ---------------------------------------------------------------------------

TEXTOS_FASES = {
    "proposal_phase_discovery":
        "<p>Profundizamos procesos, necesidades y definimos la solución junto "
        "a los referentes de cada área. Cerramos la etapa con un diseño "
        "funcional validado.</p>",
    "proposal_phase_setup":
        "<p>Preparamos Odoo con la configuración acordada y validamos los "
        "circuitos con los referentes sobre un ambiente de prueba, con datos "
        "reales.</p>",
    "proposal_phase_golive":
        "<p>Acompañamos a los usuarios y el inicio de la operación, con el "
        "ambiente de prueba disponible para seguir ajustando sin tocar "
        "producción.</p>",
    "proposal_next_steps":
        "<p>Validar el alcance, designar los referentes de cada área y acordar "
        "el plan de trabajo.</p>",
}

plantilla = upsert(
    "sale.order.template",
    [("name", "=", "Implementación Odoo estándar")],
    dict(
        TEXTOS_FASES,
        name="Implementación Odoo estándar",
        proposal_enabled=True,
        proposal_phase_discovery_article_id=articulo_metodologia.id,
        number_of_days=30,
        require_signature=True,
    ),
)

# Estimacion base de la plantilla: el esqueleto de cualquier implementacion
plantilla.estimation_line_ids.unlink()
BASE_PLANTILLA = [
    ("Relevamiento y diseño", "senior", 40, None, None),
    ("Relevamiento y diseño", "funcional", 20, None, None),
    ("Capacitación y puesta en marcha", "junior", 24, None, None),
    ("Capacitación y puesta en marcha", "funcional", 30, None, None),
    ("Gestión del proyecto", "senior", 30, None, None),
]
plantilla.estimation_line_ids = [
    (0, 0, {
        "component_product_id": componentes[componente].id,
        "name": componente,
        "target_product_id": destinos[perfil].id,
        "quantity": horas,
        "price_unit": TARIFAS[perfil],
        "show_in_proposal": bool(seccion),
        "proposal_section": seccion,
        "proposal_description": texto,
    })
    for componente, perfil, horas, seccion, texto in BASE_PLANTILLA
]
_logger.info("Plantilla %s con %s líneas base", plantilla.name,
             len(plantilla.estimation_line_ids))

# ---------------------------------------------------------------------------
# 6. Cliente FUGRAN
# ---------------------------------------------------------------------------

uruguay = env.ref("base.uy", raise_if_not_found=False)
fugran = upsert("res.partner", [("name", "=", "FUGRAN")], {
    "name": "FUGRAN",
    "is_company": True,
    "country_id": uruguay.id if uruguay else False,
    "city": "Montevideo",
    "email": "contacto@fugran.example",
    "comment": "Prospecto. Grupo regional con operaciones en Uruguay y "
               "Paraguay. Demo comercial: los datos no son reales.",
})

# ---------------------------------------------------------------------------
# 7. La estimación de FUGRAN
# ---------------------------------------------------------------------------

# (componente, perfil, horas, seccion de propuesta, texto para el cliente)
# Las lineas sin seccion quedan solo en la estimacion interna.
ESTIMACION = [
    # --- Relevamiento: interno, no viaja a la propuesta ------------------
    ("Relevamiento y diseño", "senior", 80, None, None),
    ("Relevamiento y diseño", "funcional", 30, None, None),

    # --- Aplicaciones contempladas ---------------------------------------
    ("Contabilidad Uruguay", "senior", 40, "apps",
     "Contabilidad completa de la operación uruguaya, con el plan de cuentas "
     "y los impuestos de la localización."),
    ("Contabilidad Uruguay", "junior", 40, None, None),
    ("Contabilidad Uruguay", "funcional", 30, None, None),

    ("Contabilidad Paraguay", "senior", 30, "apps",
     "Contabilidad de la operación paraguaya, con su plan de cuentas y sus "
     "impuestos, en la misma base que Uruguay."),
    ("Contabilidad Paraguay", "junior", 30, None, None),
    ("Contabilidad Paraguay", "funcional", 25, None, None),

    ("Compras", "junior", 40, "apps",
     "Circuito de compras y cuentas a pagar, desde el pedido al proveedor "
     "hasta la factura y su pago."),
    ("Compras", "funcional", 30, None, None),

    ("Ventas", "junior", 40, "apps",
     "Circuito de ventas y cuentas a cobrar, con la facturación y el "
     "seguimiento de la cobranza."),
    ("Ventas", "funcional", 30, None, None),

    ("Inventario", "junior", 40, "apps",
     "Gestión de inventarios de insumos y materiales, con sus movimientos y "
     "valorización."),
    ("Inventario", "funcional", 30, None, None),

    ("Bancos y conciliación", "senior", 20, "apps",
     "Cuentas bancarias en moneda local y en dólares, con la conciliación "
     "de los movimientos."),
    ("Bancos y conciliación", "junior", 20, None, None),
    ("Bancos y conciliación", "funcional", 15, None, None),

    ("Órdenes de servicio", "senior", 30, "apps",
     "Cada servicio se gestiona como una orden de trabajo trazable, desde que "
     "el cliente la solicita hasta que se factura, con el registro de horas y "
     "de los insumos aplicados."),
    ("Órdenes de servicio", "junior", 30, None, None),
    ("Órdenes de servicio", "funcional", 40, None, None),

    # --- Datos, integraciones y limites ----------------------------------
    ("Facturación electrónica Uruguay (CFE)", "senior", 30, "integrations",
     "Emisión de comprobantes fiscales electrónicos ante la DGI, con la "
     "localización uruguaya desarrollada por Primate."),
    ("Facturación electrónica Uruguay (CFE)", "desarrollo", 40, None, None),

    ("Facturación electrónica Paraguay (SIFEN)", "senior", 20, "integrations",
     "Emisión de documentos electrónicos ante SIFEN para la operación "
     "paraguaya."),
    ("Facturación electrónica Paraguay (SIFEN)", "desarrollo", 120, None, None),

    ("Contabilidad bimonetaria", "senior", 10, "integrations",
     "Cada asiento guarda además su importe en una segunda moneda al tipo de "
     "cambio del día, para leer la operación de los dos países en dólares."),
    ("Contabilidad bimonetaria", "desarrollo", 40, None, None),

    ("Migración de datos maestros", "junior", 80, "integrations",
     "Carga de clientes, proveedores, productos y saldos iniciales de las dos "
     "empresas."),
    ("Migración de datos maestros", "funcional", 20, None, None),

    # --- Procesos y funcionalidades --------------------------------------
    ("Capacitación y puesta en marcha", "junior", 40, "processes",
     "Capacitación por área sobre el ambiente ya validado y acompañamiento "
     "durante el arranque."),
    ("Capacitación y puesta en marcha", "funcional", 50, None, None),

    # --- Gestion del proyecto: interno -----------------------------------
    ("Gestión del proyecto", "senior", 60, None, None),
]

# ---------------------------------------------------------------------------
# 8. La cotización
# ---------------------------------------------------------------------------

cotizacion = env["sale.order"].search([
    ("partner_id", "=", fugran.id),
    ("state", "in", ("draft", "sent")),
], limit=1)
if not cotizacion:
    cotizacion = env["sale.order"].create({"partner_id": fugran.id})

cotizacion.write({
    "pricelist_id": tarifa_usd.id,
    "sale_order_template_id": plantilla.id,
    "proposal_enabled": True,
})

# Los textos de la pagina 03 vienen de la plantilla
cotizacion.write(dict(
    TEXTOS_FASES,
    proposal_phase_discovery_article_id=articulo_metodologia.id,
))

cotizacion.write({
    "proposal_company": """
<p>FUGRAN integra un grupo regional con presencia en varios países de
Latinoamérica. Esta propuesta alcanza las operaciones de <b>Uruguay y
Paraguay</b>, que combinan prestación de servicios con venta de productos.</p>
<p>La prestación de servicios se organiza en cuatro líneas, y cada servicio se
identifica y se sigue como una orden de trabajo con principio y fin.</p>
""",
    "proposal_situation": """
<p>El área de administración y finanzas del grupo está en un proceso de
reestructuración, con las oficinas de la región incorporándose a una misma
conducción.</p>
<p>Las operaciones de Uruguay y Paraguay se apoyan hoy en herramientas que no
están integradas entre sí, de modo que la información de la operación y la
información contable se concilian a mano.</p>
""",
    "proposal_priorities": """
<p>El punto de partida es cubrir íntegramente la gestión administrativa y
contable: <b>cuentas a pagar, cuentas a cobrar, inventarios, bancos y
contabilidad</b> de las dos empresas.</p>
<p>Sobre esa base, incorporar la <b>gestión de las órdenes de servicio</b> en el
mismo sistema, para que el costo y el resultado de cada servicio se construyan
con los datos de la propia operación.</p>
<p>Y poder leer las dos operaciones con un criterio común, en una moneda que
permita decidir sobre el conjunto.</p>
""",
    "proposal_apps_intro": """
<p>Las aplicaciones que se implementan en esta etapa, para las dos empresas:</p>
""",
    "proposal_processes": """
<p>Los circuitos se implementan completos y conectados entre sí: lo que se
registra en la operación es lo que alimenta la contabilidad, sin recarga
manual de información.</p>
""",
    "proposal_integrations": """
<p>La solución contempla la facturación electrónica de los dos países y la
lectura bimonetaria de la contabilidad.</p>
<p>Queda fuera de esta etapa la implementación en las demás oficinas del grupo,
que se evaluará con la experiencia de Uruguay y Paraguay.</p>
""",
    "proposal_company_article_id": False,
})

# --- Carga de la estimación -------------------------------------------------

cotizacion.estimation_line_ids.unlink()
cotizacion.estimation_line_ids = [
    (0, 0, {
        "component_product_id": componentes[componente].id,
        "name": componente,
        "target_product_id": destinos[perfil].id,
        "quantity": horas,
        "price_unit": TARIFAS[perfil],
        "order_line_description": None,
        "show_in_proposal": bool(seccion),
        "proposal_section": seccion,
        "proposal_description": texto,
    })
    for componente, perfil, horas, seccion, texto in ESTIMACION
]

# --- Generación de las líneas de cotización ---------------------------------

cotizacion.action_generate_order_lines()

env.cr.commit()

total_horas = sum(cotizacion.estimation_line_ids.mapped("quantity"))
_logger.info("=" * 60)
_logger.info("Cotización %s para %s", cotizacion.name, fugran.name)
_logger.info("Líneas de estimación: %s (%s horas)",
             len(cotizacion.estimation_line_ids), total_horas)
_logger.info("Líneas de cotización: %s", len(cotizacion.order_line))
_logger.info("Total: %s %s", cotizacion.amount_untaxed,
             cotizacion.currency_id.name)
_logger.info("Portal: %s", cotizacion.get_portal_url())
_logger.info("=" * 60)

print("\nCotización:", cotizacion.name)
print("Total:", cotizacion.amount_untaxed, cotizacion.currency_id.name)
print("Horas:", total_horas)
print("Portal:", cotizacion.get_portal_url())
