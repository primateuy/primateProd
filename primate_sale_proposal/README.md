# primate_sale_proposal

Convierte una cotización de Odoo en la **propuesta comercial de Primate**: la
misma cotización, navegable en el portal con el diseño de la agencia y
descargable en un PDF que reproduce la plantilla, firma incluida.

| | |
|---|---|
| Versión | 19.0.1.3.0 |
| Depende de | `primate_sale_estimation`, `sale_management`, `portal` |
| Licencia | LGPL-3 |
| Enterprise | no hace falta: ni Knowledge, ni Sign, ni Documents |

## Cómo se usa

1. En la cotización, pestaña **Propuesta** → activar **Generar propuesta**.
   Con el interruptor apagado la cotización se comporta como una cotización
   estándar de Odoo: ni el portal ni el PDF cambian en nada.
2. Completar los recuadros de las tres páginas. Cada recuadro es un campo
   HTML y puede enlazar opcionalmente un **artículo**.
3. En la pestaña **Estimación**, marcar las líneas que viajan a la propuesta
   con **Mostrar en la propuesta** y elegirles la sección:

   | Sección | Dónde sale |
   |---|---|
   | `apps` | "Aplicaciones contempladas" (página 02) |
   | `processes` | "Procesos y funcionalidades" (página 02) |
   | `integrations` | "Datos, integraciones y límites" (página 02) |

   En "Aplicaciones contempladas" cada línea se muestra con el **ícono del
   producto componente** (su `image_128`), el nombre y el texto para el
   cliente, **deduplicadas por componente**: si Contabilidad tiene horas de
   senior y de junior, el cliente ve Contabilidad una sola vez.

   En "Procesos y funcionalidades" y "Datos, integraciones y límites" no hay
   ícono: ahí el componente es lo único que se imprime como **título** de cada
   entrada. Una línea sin componente sale como un párrafo suelto, sin
   encabezado.

**Las horas y los precios de la estimación nunca se muestran** en las secciones
de propuesta. Lo único económico que ve el cliente es la cotización estándar.

## El catálogo de componentes

Un **componente** es la parte del trabajo que representa una línea de
estimación, y es lo que el cliente ve en la propuesta: el nombre y el ícono de
cada aplicación, o el título de cada proceso.

La regla del catálogo es que un componente sea **una aplicación de Odoo o un
servicio de implementación**, nunca algo propio de un cliente. «Maestros de
ascensores y edificios» no es un componente: es **Contactos**, y lo que ese
cliente hace ahí se cuenta en el texto de la propuesta. Si no, cada cliente
deja atrás un puñado de productos que no se reutilizan, y con el ícono de
Contactos igual.

El catálogo vive en `models/product_template.py`, en la constante
`COMPONENTES_PROPUESTA`: una lista de `(nombre, módulo de Odoo del ícono)`.
Se agregan componentes nuevos ahí.

Lo carga el `<function>` de `data/proposal_components.xml`, que corre en cada
instalación **y en cada actualización** del módulo. Es idempotente:

* si el componente no existe, lo crea en la compañía activa, con el ícono
  sacado del `static/description/icon.png` de la app;
* si ya existe **por nombre**, lo adopta en vez de duplicarlo: no le toca ni
  el nombre ni la compañía, solo le completa el ícono si le falta. Eso respeta
  lo que se hubiera cargado a mano antes;
* le deja un ID externo `primate_sale_proposal.component_<slug>`.

El ícono se busca por `get_module_path`, en el `addons_path` de la instalación
y no en una ruta fija, así funciona igual en local y en producción. **Si la app
no está, el componente queda sin ícono y la propuesta usa el placeholder**: no
es motivo para que falle la instalación. Es lo que pasa con las apps de
Enterprise (Planificación, Documentos, Calidad, Nómina…) sobre una base
Community.

Por qué vive acá y no en `primate_sale_estimation`: ese módulo es neutro de
rubro a propósito —sirve igual en obra, eventos o servicios—, y ahí «las apps
de Odoo» no significan nada. La propuesta, en cambio, ya es de Primate
implementando Odoo.

## Qué se arma solo

| Página | Contenido |
|---|---|
| Portada | Arte de la agencia + nombre del cliente y fecha, como texto |
| 01 Contexto y objetivos | Tu empresa · Situación actual · Prioridades |
| 02 Solución y alcance | Aplicaciones (de la estimación) · Procesos · Datos e integraciones |
| 03 Implementación | Las tres fases + el bloque de cierre "¿Qué necesitamos para avanzar?" |

**Todas las hojas llevan al pie el sitio de la compañía**, la portada incluida.

Las secciones sin nada escrito **no se imprimen**. Si la propuesta está
activada pero no hay contenido, el PDF sale como el estándar.

## Portal

Se hereda `sale.sale_order_portal_content`, no se reescribe: la **propuesta
económica y la firma siguen siendo las nativas de Odoo**, solo con tipografía
y colores de marca.

El portal **abre con la portada**: la misma arte que la hoja 1 del PDF, con
el nombre del cliente y la fecha a la misma altura. Aparece cuando la trae el
PDF, no cuando está el interruptor prendido, para que el enlace y el adjunto
muestren lo mismo. No es un `h2`, así que no entra en la navegación.

La navegación lateral no se arma a mano. Odoo la genera a partir de los `h2`
que encuentra dentro de `#quote_content`
(`portal/static/src/interactions/sidebar.js`), así que cada sección abre con
un `h2` que es además el volanta del diseño. Queda:

> Cotización → 01 Contexto → 02 Solución → 03 Implementación → 04 Propuesta
> económica → 05 Firma

Las secciones reproducen la maqueta de la agencia: volanta, badge de banana,
título y bajada centrados, y los recuadros en crema con el cuerpo en itálica,
igual que en el PDF.

**Montserrat se carga con `@font-face` también acá**, no alcanza con nombrarla.
El tema del sitio declara Poppins y nada más, así que sin esas caras la
propuesta cae a la sans-serif del sistema en cualquier computadora donde
Montserrat no esté instalada — que es la de casi todos los clientes. Los
archivos salen del core de `web`, los mismos que usa el PDF, y la familia se
llama `MontserratPP` para no pisar lo que pueda declarar el tema.

## PDF

La propuesta **no es un reporte aparte**: se concatena dentro del PDF que
genera `sale.action_report_saleorder`. Eso importa porque ese es el mismo PDF
que se descarga del portal y el que Odoo adjunta al chatter cuando el cliente
firma, así que la propuesta viaja con la firma sin hacer nada extra.

Orden: **portada → 01, 02, 03 → cotización estándar (con firma)**.

Sobre el PDF ya armado se estampa el sitio de la compañía al pie de todas las
hojas. Va ahí y no en las plantillas porque las hojas salen de dos reportes
distintos: la propuesta, que es a sangre y no deja margen para un pie de
wkhtmltopdf, y la cotización estándar, cuyo `web.external_layout` está en
`base` y **lo comparten todas las compañías de la base**.

El enganche es `_render_qweb_pdf_prepare_streams`, el mismo que usa
`sale_pdf_quote_builder` del core. **No dependemos de ese módulo**: solo del
gancho, que está en `base`.

### El patrón de bananas detrás de la cotización

Las hojas de la cotización estándar llevan el patrón de la agencia de fondo,
atenuado al 45 % sobre blanco para que no compita con la tabla de precios y
para que la hoja quede del mismo color que las páginas 01 a 03.

**No se toca la plantilla de `sale` ni su CSS.** La cotización de Odoo no pinta
fondo, así que alcanza con dibujar el patrón primero y su contenido encima, ya
en el PDF (`_apply_sheet_background`). Se hace así y no con CSS porque
wkhtmltopdf maqueta el documento como una tira continua y después la corta en
páginas: un `background-image` se desalinea respecto de los cortes.

Detalles que importan:

- El fondo sale de un PNG convertido a PDF con Pillow, **sin pasar por QWeb**,
  así que no necesita que wkhtmltopdf alcance el servidor por HTTP ni depende
  de `report.url`.
- Se usan `scale_to` y `merge_page`, que son los únicos nombres presentes tanto
  en PyPDF2 2.x como en pypdf 3 y 4. `odoo.tools.pdf` elige una u otra
  implementación según el entorno, así que no se puede usar
  `merge_transformed_page`, que solo existe en las nuevas.
- `merge_page` no copia las anotaciones, que es donde viven los enlaces de la
  cotización: se copian a mano.
- El patrón va a **100 dpi**, no a 150: se embebe una vez por hoja, y a 100 dpi
  no se distingue ni ampliado al 300 % pero ocupa la mitad (~44 KB por hoja).

### Detalles de maquetado que no son obvios

- El motor es **wkhtmltopdf**: nada de flex ni grid. Todo con tablas y medidas
  en mm.
- Cada sección es una tabla con `thead`, para que **el volanta y el badge se
  repitan** si un recuadro largo parte de página.
- El cuerpo va en **una fila por bloque**, no en una fila gigante:
  wkhtmltopdf no parte una fila de tabla, y con un solo `<tr>` empujaba todo
  el contenido a la página siguiente dejando una página con solo el
  encabezado.
- El `div.article` **no es decorativo**: Odoo extrae de ahí el cuerpo de cada
  documento y lo reenvuelve en `web.minimal_layout`, que es lo que agrega el
  `<base href>` y el charset. Sin ese envoltorio wkhtmltopdf no resuelve
  ninguna URL relativa y el acentuado sale roto.
- Odoo le pone la clase `container` al `body`, que es Bootstrap y deja ~11 mm
  de padding. En un A4 a sangre eso se ve como una franja blanca en el borde,
  por eso el CSS la neutraliza.
- Tipografía **Montserrat**, que ya viene en el core de Odoo
  (`web/static/fonts/google/Montserrat/`) y también está en Odoo.sh: no se
  duplican las fuentes en este módulo.

### Fuentes en local (macOS)

En el Mac de desarrollo el PDF sale en Helvetica, no en Montserrat. **No es
del módulo**: ese `wkhtmltopdf` no carga ninguna fuente web, ni siquiera por
data URI ni la Montserrat instalada en el sistema, y el reporte estándar de
Odoo también sale en Helvetica. En Odoo.sh (Linux) carga normalmente.

Para comprobarlo:

```sh
wkhtmltopdf --version   # 0.12.6 (with patched qt)
```

### Render en local

wkhtmltopdf resuelve las imágenes y las fuentes por HTTP contra
`report.url`, y si no está, contra `web.base.url`. En la base local
`web.base.url` apunta a producción, así que hace falta:

```sql
INSERT INTO ir_config_parameter (key, value, create_uid, write_uid, create_date, write_date)
VALUES ('report.url', 'http://localhost:19094', 1, 1, now(), now())
ON CONFLICT (key) DO UPDATE SET value = excluded.value;
```

Sin eso el PDF sale sin portada y con los acentos rotos.
**No tocar `web.base.url`**, que es lo que usan los enlaces que se mandan al
cliente.

## Artículos

`primate.proposal.article` reemplaza a Knowledge, que es de Enterprise. Son
páginas publicadas con el estilo de la propuesta, en
`/proposal/article/<id>?access_token=...`, con acceso por token igual que la
cotización en el portal.

- En el **portal** el recuadro muestra su texto (o el resumen del artículo si
  el recuadro está vacío) más un enlace "Ver más".
- En el **PDF** muestra el texto, la **URL absoluta** y un **QR**, generado con
  la ruta nativa `/report/barcode/`.

Se administran en **Ventas → Configuración → Artículos de propuesta**.

El diseño está preparado para que un futuro `primate_sale_proposal_knowledge`
permita enlazar artículos de Knowledge en Enterprise: los recuadros consumen
el artículo por `_get_proposal_article_url()` y por `name` / `body`, no por
este modelo en concreto. **Ese puente no está implementado.**

## Plantillas de cotización

`sale.order.template` tiene los mismos campos como valores por defecto,
incluido `proposal_enabled`. Al elegir la plantilla se copian **solo los
recuadros que la plantilla tiene escritos**, así una plantilla que solo define
la página 03 no borra lo ya redactado para las páginas 01 y 02.

Los textos genéricos de la agencia para la página 03 van cargados en la
plantilla "Implementación Odoo estándar" (ver `scripts/load_fugran_demo.py`).

## Assets de la agencia

El arte sale del PDF de la agencia (`docs/agencia/`), que es A3 vertical y
casi todo vectorial. `docs/agencia/extraer_assets.py` lo rasteriza a A4,
quita los textos placeholder **a nivel de contenido del PDF** (sin pintar un
rectángulo encima, de modo que el patrón de bananas queda intacto) y deja en
`static/src/img/`:

| Archivo | Qué es |
|---|---|
| `portada_fondo.png` | Portada sin el nombre del cliente ni la fecha |
| `banana_badge.png` | El badge del encabezado, con transparencia |
| `componente_placeholder.png` | Ícono por defecto de un componente sin imagen |
| `fondo_hoja.png` | El patrón al 45 %, de fondo de la cotización |

```sh
.venv/bin/python docs/agencia/extraer_assets.py
```

Los colores están muestreados del PDF, **no de la guía de marca**, que difiere:

| | Guía | PDF de la agencia |
|---|---|---|
| Violeta | `#362255` | **`#332158`** |
| Teal | `#56AEA0` | **`#50B1A1`** |
| Crema | `#F6F1EB` | **`#F2EBE2`** |

## Quién lo ve y dónde

Igual que en `primate_sale_estimation`, con una diferencia que importa: acá el
flag por compañía no es sólo comodidad. El arte de la propuesta es **el de la
agencia de Primate** — la portada, el patrón de bananas, el badge del
encabezado —, así que una compañía que lo prenda sin querer le manda al cliente
un PDF con la marca equivocada. Por eso arranca apagado en todas.

* **Flag por compañía**: *Ventas › Ajustes › «Propuesta comercial»*
  (`res.company.sale_proposal_enabled`). El ajuste ni aparece si la compañía no
  tiene antes la estimación habilitada, porque los listados de aplicaciones y
  procesos salen de las líneas de estimación marcadas.
* **Grupo**: *Propuesta comercial*, segundo escalón del privilegio «Estimación
  y propuesta». Implica el grupo de estimación.

Las dos condiciones viajan juntas en `sale.order._proposal_is_active()`, que es
lo que consultan el PDF, el portal y `_has_proposal_content()`. No se repiten
como un `and` en cada lugar a propósito: si se olvidara en uno solo, una
cotización vieja con el interruptor ya marcado seguiría generando la propuesta
en una compañía que la tiene apagada. El interruptor de la cotización
(`proposal_enabled`) no se toca nunca: manda la compañía.

Lo que **no** mira la compañía es la ruta pública de los artículos
(`/proposal/article/<id>`): el acceso ahí es por token, como el de la
cotización en el portal.

Al actualizar, `migrations/19.0.1.1.0/post-migrate.py` prende el flag sólo en
las compañías que ya tienen cotizaciones con la propuesta activada.

## Pruebas

```sh
cd ~/Desktop/Odoo/shared/odoo/community-19.0
../../clients/primate-innobyt/.venv/bin/python odoo-bin \
    --config ../../clients/primate-innobyt/primate-innobyt.conf \
    -u primate_sale_proposal --test-enable \
    --test-tags=/primate_sale_proposal --stop-after-init
```

Hay que **parar el servidor antes**: la corrida levanta su propio HTTP en el
mismo puerto.

Las pruebas del PDF trabajan sobre el **HTML de los reportes**, no sobre los
bytes del PDF: dentro de una transacción de test wkhtmltopdf no llega al
servidor para resolver los assets y devuelve un PDF vacío. El HTML es lo que
escribe este módulo; que wkhtmltopdf lo imprima es responsabilidad de Odoo.
