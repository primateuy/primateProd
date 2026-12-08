# -*- coding: utf-8 -*-
"""Repone en una base que ya tenia el modulo lo que el `post_init_hook` hace al instalar.

Hace falta el script aparte porque `post_init_hook` corre solo en la
instalacion: en las bases donde el modulo ya estaba, una actualizacion a secas
dejaria la pestaña apagada para todo el mundo.
"""

from odoo import SUPERUSER_ID, api

from odoo.addons.primate_sale_estimation import post_init_hook


def migrate(cr, version):
    if not version:
        return
    post_init_hook(api.Environment(cr, SUPERUSER_ID, {}))
