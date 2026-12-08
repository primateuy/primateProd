# -*- coding: utf-8 -*-
"""Ruta publica de los articulos de propuesta."""

from werkzeug.exceptions import Forbidden, NotFound

from odoo import http
from odoo.http import request
from odoo.tools import consteq


class ProposalArticleController(http.Controller):

    @http.route(
        "/proposal/article/<int:article_id>",
        type="http",
        auth="public",
        website=False,
        sitemap=False,
    )
    def proposal_article(self, article_id, access_token=None, **kwargs):
        """Muestra un artículo de propuesta a quien tenga el enlace.

        El acceso es por token, igual que el de la cotización en el portal:
        el artículo no se lista en ningún lado y no se puede adivinar.
        """
        articulo = request.env["primate.proposal.article"].sudo().browse(
            article_id
        ).exists()
        if not articulo:
            raise NotFound()

        usuario_interno = request.env.user.has_group("base.group_user")
        if not usuario_interno:
            if not access_token or not articulo.access_token:
                raise Forbidden()
            if not consteq(articulo.access_token, access_token):
                raise Forbidden()

        return request.render(
            "primate_sale_proposal.proposal_article_page",
            {"article": articulo},
        )
