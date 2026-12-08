# Copyright 2026 - PrimateUY
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import models, fields


class ResCompany(models.Model):
	_inherit = "res.company"

	primate_helpdesk_sender_email = fields.Char(
		string="Remitente de soporte",
		help="Dirección usada en las respuestas de los equipos de soporte que no definen "
			 "la suya. Tiene que ser una casilla con credenciales propias en el servidor "
			 "saliente: los buzones compartidos no pueden autenticarse por sí mismos.",
	)
	primate_helpdesk_sender_mail_server_id = fields.Many2one(
		comodel_name="ir.mail_server",
		string="Servidor saliente de soporte",
		ondelete="set null",
		help="Servidor SMTP usado en esas respuestas cuando el equipo no define uno.",
	)
