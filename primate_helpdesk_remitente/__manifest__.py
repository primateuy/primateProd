# Copyright 2026 - PrimateUY
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

{
	"name": "Helpdesk - Remitente del equipo",
	"summary": "Las respuestas al cliente salen desde el correo del equipo de soporte y no desde el del usuario.",
	"version": "19.0.1.0.0",
	"category": "Services/Helpdesk",
	"author": "PrimateUY",
	"website": "https://primateuy.com",
	"license": "AGPL-3",
	"depends": [
		"helpdesk",
	],
	"data": [
		"views/res_company_views.xml",
		"views/helpdesk_team_views.xml",
	],
	"installable": True,
	"application": False,
}
