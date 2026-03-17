from trytond.pool import Pool

from .models.contrato import Contrato
from .wizard.completar_contrato import CompletarContrato, CompletarContratoStart


def register():
    Pool.register(
        Contrato,
        CompletarContratoStart,
        module='contratos_procuraduria',
        type_='model',
    )
    Pool.register(
        CompletarContrato,
        module='contratos_procuraduria',
        type_='wizard',
    )
