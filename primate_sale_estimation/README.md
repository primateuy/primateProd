# primate_sale_estimation

Pestaña **Estimación** dentro de la cotización: el detalle interno de cuánto
trabajo lleva lo que se está cotizando, y un botón que lo convierte en líneas
de venta.

Reemplaza la planilla de cálculo donde hoy se estima antes de cotizar, con la
ventaja de que la estimación queda pegada a la cotización y se puede consultar
después, cuando hay que comparar lo estimado contra lo real.

Es **genérico a propósito**: habla de *componentes*, *recursos* y *productos
destino*, no de "módulos" ni "perfiles", así que sirve igual para una empresa
de obra, de eventos o de servicios. Lo que es específico de las propuestas de
Primate vive en `primate_sale_proposal`.

| | |
|---|---|
| Versión | 19.0.1.0.0 |
| Depende de | `sale_management` |
| Licencia | LGPL-3 |

## Cómo se usa

1. En una cotización en estado *presupuesto* o *enviada*, abrir la pestaña
   **Estimación**. Solo la ven los usuarios del grupo de ventas; el cliente
   nunca la ve, ni en el portal ni en los reportes.
2. Cargar una línea por cada combinación de componente y recurso:

   | Campo | Para qué |
   |---|---|
   | **Componente** | Qué parte del trabajo es (ej. *Contabilidad*). Opcional. |
   | **Descripción interna** | Notas para el equipo. No la ve el cliente. |
   | **Producto destino** | A qué línea de la cotización suma (ej. *Horas senior*). |
   | **Cantidad** · **Precio unitario** | El precio arranca del precio de lista del destino según la tarifa de la cotización, y se puede pisar. |
   | **Texto para la línea de venta** | Se agrega a la descripción de la línea destino. |

   Se pueden agregar **secciones** y **notas** para organizar, igual que en las
   líneas de venta. No suman.

3. Abajo de la pestaña está el **total estimado** y el desglose de cantidad y
   subtotal por producto destino.
4. **Generar / actualizar líneas de cotización** agrupa todo por producto
   destino y crea o actualiza una línea de venta por cada uno.

## Qué hace exactamente el botón

- Agrupa por producto destino y suma cantidades.
- Si para un mismo destino hay precios unitarios distintos, usa el **promedio
  ponderado** y lo avisa en el chatter.
- La descripción de la línea es la descripción de venta del producto más los
  textos de las líneas de estimación, uno por renglón. **No incluye el
  desglose de horas**: el cliente no tiene por qué ver cuántas horas hay
  detrás de cada cosa.
- Las líneas que genera quedan marcadas con `estimation_generated`. Al
  regenerar se **actualizan, no se duplican**, y las que se quedaron sin
  estimación detrás **se eliminan**.
- Las líneas que se cargaron a mano **no se tocan nunca**.
- Solo funciona en estados `draft` y `sent`. Confirmada la orden, la pestaña
  queda de solo lectura como registro de cómo se armó el precio.

## Plantillas de cotización

`sale.order.template` tiene su propia pestaña **Estimación base**. Al elegir
la plantilla en una cotización, esas líneas se copian y los precios se
recalculan contra la tarifa de esa cotización.

La copia se dispara con un `@api.onchange`, que es como `sale_management` copia
las líneas de venta en Odoo 19. Para cargas programáticas (scripts, migraciones)
hay que llamar a `_apply_estimation_template()`, que hace lo mismo sin depender
del onchange.

## Reporte interno

**Ventas → Informes → Estimaciones**: vistas lista y pivot sobre
`sale.estimation.line`, agrupables por cotización, componente o producto
destino. Es la vista para responder "cuántas horas de senior llevamos
estimadas en Contabilidad en lo que va del año".

Desde la pestaña también está el botón **Ver reporte de estimación**, que abre
el mismo reporte filtrado en esa cotización.

## Modelos

| Modelo | Qué es |
|---|---|
| `sale.estimation.line.mixin` | Abstracto con los campos comunes |
| `sale.estimation.line` | La línea colgando de una `sale.order` |
| `sale.order.template.estimation.line` | La línea colgando de una plantilla |

## Pruebas

```sh
cd ~/Desktop/Odoo/shared/odoo/community-19.0
../../clients/primate-innobyt/.venv/bin/python odoo-bin \
    --config ../../clients/primate-innobyt/primate-innobyt.conf \
    -u primate_sale_estimation --test-enable \
    --test-tags=/primate_sale_estimation --stop-after-init
```

Cubren: generación y regeneración sin duplicar, líneas manuales intactas,
destinos que se quedan sin estimación, promedio ponderado con aviso,
descripción sin horas, secciones y notas que no suman, bloqueo con la orden
confirmada y copia desde la plantilla.
