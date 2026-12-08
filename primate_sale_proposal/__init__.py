# -*- coding: utf-8 -*-
from . import models
from . import controllers


def post_init_hook(env):
    """Repone, al instalar o actualizar, el estado que habia antes del cambio.

    Mismo criterio que en `primate_sale_estimation`: el grupo se le da a quien
    ya tenia la pestaña (todo vendedor) y el flag se prende solo donde la
    propuesta ya se estaba usando. Una compania que nunca la uso arranca con
    ella apagada, que es el punto del cambio: el arte de la propuesta es el de
    Primate y no tiene por que aparecer en otra compania del entorno.
    """
    grupo = env.ref("primate_sale_proposal.group_sale_proposal")
    vendedores = env.ref("sales_team.group_sale_salesman").all_user_ids
    if vendedores:
        grupo.user_ids = [(4, usuario.id) for usuario in vendedores]

    con_propuesta = env["sale.order"].sudo().search([("proposal_enabled", "=", True)])
    companias = con_propuesta.company_id
    if companias:
        companias.sudo().write({
            "sale_proposal_enabled": True,
            # La propuesta no funciona sin la estimacion: los listados de
            # aplicaciones y procesos salen de las lineas marcadas.
            "sale_estimation_enabled": True,
        })
