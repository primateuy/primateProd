# -*- coding: utf-8 -*-
# Autogestión de la ficha del sitio desde Preferencias.
#
# Por qué pasa por res.users y no por hr.employee: un usuario interno normal NO tiene ACL sobre
# hr.employee (ver hr/security/ir.model.access.csv; base.group_user solo lee hr.employee.public).
# El patrón de Odoo para que alguien edite sus propios datos de empleado es exponerlos como
# related en res.users y declararlos en SELF_READABLE_FIELDS / SELF_WRITEABLE_FIELDS: res.users
# eleva a sudo la escritura cuando el usuario escribe sobre sí mismo y todos los campos están en
# esa lista (ver base/models/res_users.py, write()).
#
# El control de permiso NO puede vivir en esas listas: _self_accessible_fields() está cacheado
# con ormcache global (no por usuario), así que devolver listas distintas según el grupo filtraría
# el permiso de un usuario a otro. Por eso las listas son fijas y el grupo se chequea en write().
#
# Tampoco puede vivir en un groups="..." de la vista: res.users.get_view() renderiza la vista de
# Preferencias como SUPERUSER (hr/models/res_users.py), y como el superusuario tiene todos los
# grupos, el atributo no filtraría nada. De ahí el campo calculado website_team_can_edit, que se
# evalúa sobre datos y no sobre el arch.

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

# Campos que el usuario puede editar de su propia ficha. Orden y publicación quedan fuera a
# propósito: el orden en la página de Equipo es una decisión del sitio, no del empleado.
WEBSITE_TEAM_WRITABLE_FIELDS = [
    "website_team_published",
    "website_team_show_photo",
    "website_team_show_role",
    "website_team_show_bio",
    "website_team_show_email",
    "website_team_show_socials",
    "website_team_role",
    "website_team_bio",
    "website_team_linkedin",
    "website_team_github",
    "website_team_x",
]

# Solo lectura, pero tienen que estar en SELF_READABLE_FIELDS o el formulario de Preferencias no
# los puede leer (read() solo eleva a sudo si TODOS los campos pedidos son self-readable).
WEBSITE_TEAM_READONLY_FIELDS = [
    "website_team_can_edit",
    "website_team_url",
]


class ResUsers(models.Model):
    _inherit = "res.users"

    # Prefijo website_team_ y no website_: res.users hereda los campos de res.partner vía
    # _inherits, y ahí ya viven website, website_description y compañía. Un nombre repetido
    # pisaría el campo del partner.
    website_team_published = fields.Boolean(
        related="employee_id.website_published", string="Publicar en el sitio",
        readonly=False, related_sudo=False)
    website_team_url = fields.Char(
        related="employee_id.website_url", string="Enlace en el sitio", readonly=True)

    website_team_show_photo = fields.Boolean(
        related="employee_id.website_show_photo", string="Mostrar foto",
        readonly=False, related_sudo=False)
    website_team_show_role = fields.Boolean(
        related="employee_id.website_show_role", string="Mostrar cargo público",
        readonly=False, related_sudo=False)
    website_team_show_bio = fields.Boolean(
        related="employee_id.website_show_bio", string="Mostrar bio",
        readonly=False, related_sudo=False)
    website_team_show_email = fields.Boolean(
        related="employee_id.website_show_email", string="Mostrar email de contacto",
        readonly=False, related_sudo=False)
    website_team_show_socials = fields.Boolean(
        related="employee_id.website_show_socials", string="Mostrar redes",
        readonly=False, related_sudo=False)

    website_team_role = fields.Char(
        related="employee_id.website_role", string="Cargo público",
        readonly=False, related_sudo=False)
    website_team_bio = fields.Text(
        related="employee_id.website_bio", string="Bio",
        readonly=False, related_sudo=False)
    website_team_linkedin = fields.Char(
        related="employee_id.website_linkedin", string="LinkedIn",
        readonly=False, related_sudo=False)
    website_team_github = fields.Char(
        related="employee_id.website_github", string="GitHub",
        readonly=False, related_sudo=False)
    website_team_x = fields.Char(
        related="employee_id.website_x", string="X",
        readonly=False, related_sudo=False)

    website_team_can_edit = fields.Boolean(
        string="Puede gestionar su ficha del equipo",
        compute="_compute_website_team_can_edit",
        help="Técnico: controla la visibilidad de la pestaña Sitio web en Preferencias.")

    @property
    def SELF_READABLE_FIELDS(self):
        return (super().SELF_READABLE_FIELDS
                + WEBSITE_TEAM_WRITABLE_FIELDS
                + WEBSITE_TEAM_READONLY_FIELDS)

    @property
    def SELF_WRITEABLE_FIELDS(self):
        return super().SELF_WRITEABLE_FIELDS + WEBSITE_TEAM_WRITABLE_FIELDS

    @api.depends("employee_id")
    @api.depends_context("uid")
    def _compute_website_team_can_edit(self):
        """Solo con el grupo y con empleado en la compañía activa: sin empleado no hay ficha."""
        habilitado = self.env.user.has_group("primate_website_team.group_website_team_self")
        for user in self:
            user.website_team_can_edit = habilitado and bool(user.employee_id)

    def write(self, vals):
        """Exige el grupo para tocar la ficha del sitio.

        Sin este chequeo, cualquier usuario podría escribir estos campos por RPC sobre su propio
        registro: res.users.write() eleva a sudo cuando todos los campos son self-writeable, y
        entonces la ACL de hr.employee ya no lo frena. Se deja pasar a RRHH, que edita las fichas
        desde el formulario de empleado con sus propios permisos.
        """
        if (not self.env.su
                and set(vals) & set(WEBSITE_TEAM_WRITABLE_FIELDS)
                and not self.env.user.has_group("primate_website_team.group_website_team_self")
                and not self.env.user.has_group("hr.group_hr_user")):
            raise AccessError(_(
                "No tenés permiso para editar tu ficha del equipo en el sitio web. "
                "Pedíselo a Recursos Humanos."))
        return super().write(vals)
