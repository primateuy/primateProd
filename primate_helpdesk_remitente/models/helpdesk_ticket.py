# Copyright 2026 - PrimateUY
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import models


class HelpdeskTicket(models.Model):
	_inherit = "helpdesk.ticket"

	def _primate_is_customer_message(self, subtype_xmlid, subtype_id):
		"""Indica si el mensaje es una respuesta al cliente y no una nota interna."""
		comment_id = self.env["ir.model.data"]._xmlid_to_res_id("mail.mt_comment")
		if subtype_xmlid:
			return subtype_xmlid == "mail.mt_comment"
		if subtype_id:
			return subtype_id == comment_id
		# Sin subtipo explícito Odoo publica una nota interna: no se toca.
		return False

	def message_post(self, *, subtype_xmlid=None, subtype_id=False, **kwargs):
		"""Fuerza el remitente del equipo en las respuestas que salen al cliente."""
		if self and self._primate_is_customer_message(subtype_xmlid, subtype_id):
			sender = self.team_id._primate_get_sender() if self.team_id else False
			# Solo si nadie fijó ya un remitente explícito (plantillas, compositor completo).
			if sender and not kwargs.get("email_from"):
				# El autor real se conserva para la trazabilidad interna del chatter.
				kwargs.setdefault("author_id", self.env.user.partner_id.id)
				kwargs["email_from"] = sender
				# La firma del usuario delataría quién contestó.
				kwargs["email_add_signature"] = False
				server = self.team_id._primate_get_mail_server()
				if server and not kwargs.get("mail_server_id"):
					kwargs["mail_server_id"] = server.id
		return super().message_post(subtype_xmlid=subtype_xmlid, subtype_id=subtype_id, **kwargs)
