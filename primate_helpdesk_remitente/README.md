# Helpdesk - Remitente del equipo

Hace que las respuestas a los clientes salgan con el correo del equipo de soporte
y no con el del usuario que las escribe.

## Por qué hace falta

El servidor de correo saliente solo decide **por qué casilla SMTP** sale el mensaje;
el campo `De` que ve el cliente es el `email_from` del `mail.message`, que Odoo
rellena con el correo del autor (`_message_compute_author`). El alias del equipo
de Helpdesk solo fija el `Reply-To` (`helpdesk_ticket.py::_notify_get_reply_to`).
Por eso, sin este módulo, una respuesta de Diego sale como
`"Diego Garciacelay" <diego@primate.uy>` aunque el equipo tenga su propio alias.

## Qué hace

En cada equipo (Soporte > Configuración > Equipos), pestaña *Canales*:

- **Responder como el equipo**: activa el remitente propio del equipo.
- **Nombre del remitente**: lo que ve el cliente. Vacío = nombre del equipo.
- **Correo del remitente**: dirección del campo `De`. Vacío = alias del equipo.
- **Servidor saliente**: fuerza el servidor SMTP. Vacío = el que elija Odoo
  comparando la dirección con el `from_filter` de cada servidor.

Con la opción activa, al responder al cliente desde el chatter:

- el `De` pasa a ser el remitente del equipo;
- el `Reply-To` lleva el mismo nombre (sin el del agente) y sigue apuntando al
  alias del equipo, así las respuestas vuelven al ticket;
- no se adjunta la firma del usuario (`email_add_signature = False`).

Las **notas internas** y el autor del mensaje en el chatter no cambian: internamente
se sigue viendo quién contestó.

## Valores por defecto de la compañía

En *Ajustes > Usuarios y compañías > Compañías*, pestaña *Información general*:

- **Remitente de soporte**: dirección que usan los equipos que no definen la suya.
- **Servidor saliente de soporte**: servidor SMTP para esas respuestas.

Así se configura una sola vez para todos los equipos. El nombre visible sigue siendo
el de cada equipo, por lo que el cliente ve `"Soporte Brum Costa" <soporte@primate.uy>`.

## Requisito en el servidor de correo

Los servidores salientes de Primate usan OAuth de Outlook
(`smtp_authentication = 'outlook'`). Ese módulo fija el `from_filter` a la cuenta
autenticada: *"The Outlook mail servers can only be used for the user personal email
address"* (`microsoft_outlook/models/ir_mail_server.py`). Y un **buzón compartido** de
Microsoft 365 no tiene credenciales propias, así que no puede autenticarse por sí mismo.

Consecuencias:

- Lo que funciona sin tocar Exchange es enviar desde la **casilla real** con la que se
  autentica el servidor (`soporte@primate.uy`). Es lo que hace el valor por defecto de
  la compañía. El `Reply-To` sigue apuntando al buzón del equipo, así que las respuestas
  vuelven al ticket; y si alguien responde a la dirección del `De`, Odoo igual la rutea
  al ticket por las cabeceras `In-Reply-To`/`References`, siempre que ese buzón se lea
  con un servidor entrante.
- Para que el `De` sea el buzón compartido del cliente hace falta darle permiso
  *Enviar como* (Send As) a la cuenta que autentica el servidor, en Exchange. Recién
  entonces conviene completar **Correo del remitente** en el equipo. Sin ese permiso,
  Exchange rechaza el envío con `5.7.60` y el correo queda en falla.
- Conviene dejar siempre fijado el **Servidor saliente**: si el remitente no coincide con
  el `from_filter` de ningún servidor, Odoo elige el que corresponde al `default_from` del
  dominio de alias (hoy `info@primate.uy`), que no es el deseado.
