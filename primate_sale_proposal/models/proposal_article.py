# -*- coding: utf-8 -*-
"""Articulos de propuesta.

Reemplazan a Knowledge, que es de Enterprise: son paginas publicadas en el
portal con el estilo de la propuesta, que se enlazan desde los recuadros.

El modulo esta pensado para que mas adelante un puente
``primate_sale_proposal_knowledge`` permita enlazar articulos de Knowledge en
Enterprise: por eso los recuadros consumen el articulo a traves de
``_get_proposal_article_url()`` y de los campos ``name`` y ``body``, y no de
este modelo en concreto.
"""

from odoo import api, fields, models


class ProposalArticle(models.Model):
    _name = "primate.proposal.article"
    _inherit = ["portal.mixin", "mail.thread"]
    _description = "Artículo de propuesta"
    _order = "name"

    name = fields.Char(string="Título", required=True, tracking=True)
    body = fields.Html(
        string="Contenido",
        sanitize_attributes=False,
        help="Lo que ve el cliente al abrir el artículo desde la propuesta.",
    )
    summary = fields.Text(
        string="Resumen",
        help="Se muestra en el recuadro de la propuesta cuando el recuadro no "
             "tiene texto propio.",
    )
    active = fields.Boolean(string="Activo", default=True)

    def _compute_access_url(self):
        super()._compute_access_url()
        for articulo in self:
            articulo.access_url = f"/proposal/article/{articulo.id}"

    def action_preview_article(self):
        """Abre el artículo como lo ve el cliente."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "target": "self",
            "url": self._get_share_url(),
        }
