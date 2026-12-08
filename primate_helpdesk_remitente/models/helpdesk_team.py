# Copyright 2026 - PrimateUY
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import models, fields, _
from odoo.tools import email_split, formataddr


class HelpdeskTeam(models.Model):
	_inherit = "helpdesk.team"

	primate_sender_active = fields.Boolean(
		string="Responder como el equipo",
		help="Las respuestas enviadas al cliente salen con el remitente del equipo "
			 "en lugar del correo personal del usuario que escribe. Las notas internas "
			 "y el registro del chatter conservan el autor real.",
	)
	primate_sender_email = fields.Char(
		string="Correo del remitente",
		help="Dirección que ve el cliente en el campo 'De'. Si se deja vacío se usa el "
			 "alias del equipo. Debe ser una casilla habilitada para enviar en el "
			 "servidor saliente (permiso 'Enviar como' en Microsoft 365).",
	)
	primate_sender_name = fields.Char(
		string="Nombre del remitente",
		help="Nombre visible junto a la dirección. Si se deja vacío se usa el nombre del equipo.",
	)
	primate_sender_mail_server_id = fields.Many2one(
		comodel_name="ir.mail_server",
		string="Servidor saliente",
		ondelete="set null",
		help="Servidor SMTP usado para estas respuestas. Si se deja vacío, Odoo lo elige "
			 "comparando la dirección del remitente con el filtro 'De' de cada servidor.",
	)

	def _primate_get_sender_email(self):
		"""Dirección a usar como remitente: la del equipo, la de la compañía o el alias."""
		self.ensure_one()
		company = self.company_id or self.env.company
		return (
			self.primate_sender_email
			or company.primate_helpdesk_sender_email
			or self.alias_email
		)

	def _primate_get_sender(self):
		"""Devuelve el remitente formateado del equipo, o False si no hay que forzarlo."""
		self.ensure_one()
		if not self.primate_sender_active:
			return False
		email = self._primate_get_sender_email()
		if not email:
			return False
		return formataddr((self.primate_sender_name or self.name or _("Soporte"), email))

	def _primate_get_mail_server(self):
		"""Servidor saliente a forzar: el del equipo, el de la compañía, o ninguno."""
		self.ensure_one()
		company = self.company_id or self.env.company
		return self.primate_sender_mail_server_id or company.primate_helpdesk_sender_mail_server_id

	def _notify_get_reply_to_batch(self, defaults=None, author_ids=None):
		"""El Reply-To tampoco debe llevar el nombre del agente que contesta."""
		res = super()._notify_get_reply_to_batch(defaults=defaults, author_ids=author_ids)
		for team in self.filtered("primate_sender_active"):
			emails = email_split(res.get(team.id) or "")
			if not emails:
				continue
			formatted = formataddr((team.primate_sender_name or team.name, emails[0]))
			# 68 caracteres: mismo limite que usa Odoo para evitar plegado del header.
			res[team.id] = formatted if len(formatted) <= 68 else emails[0]
		return res
