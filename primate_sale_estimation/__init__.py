# -*- coding: utf-8 -*-
from . import models


def post_init_hook(env):
    """Repone, al instalar o actualizar, el estado que habia antes del cambio.

    Hasta esta version la estimacion la veia todo vendedor, en todas las
    companias. Al introducir el grupo y el flag por compania, una
    actualizacion a secas apagaria la pestaña para todo el mundo. El hook
    reproduce el estado anterior donde ya se usaba:

    * el grupo se le da a quien ya tenia acceso, es decir todo vendedor;
    * el flag se prende solo en las companias que ya tienen estimaciones
      cargadas, no en todas.

    Lo segundo es el punto del cambio: una compania que nunca uso la
    estimacion arranca con ella apagada.
    """
    grupo = env.ref("primate_sale_estimation.group_sale_estimation")
    vendedores = env.ref("sales_team.group_sale_salesman").all_user_ids
    if vendedores:
        grupo.user_ids = [(4, usuario.id) for usuario in vendedores]

    companias = env["sale.estimation.line"].sudo().search([]).order_id.company_id
    if companias:
        companias.sudo().write({"sale_estimation_enabled": True})
