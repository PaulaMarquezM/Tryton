from trytond.model import ModelView, fields
from trytond.pool import Pool
from trytond.wizard import Button, StateTransition, StateView, Wizard


class CompletarContratoStart(ModelView):
    "Completar Contrato — Ingreso de Número"
    __name__ = 'contratos_procuraduria.wizard.completar.start'

    numero_contrato = fields.Char(
        "Número de Contrato",
        required=True,
        help="Ingrese el número exacto del contrato a marcar como completado",
    )
    resultado = fields.Char("Resultado", readonly=True)


class CompletarContrato(Wizard):
    "Completar Contrato"
    __name__ = 'contratos_procuraduria.wizard.completar'

    start = StateView(
        'contratos_procuraduria.wizard.completar.start',
        'contratos_procuraduria.view_completar_wizard_start',
        [
            Button("Cancelar", 'end', 'tryton-cancel'),
            Button("Completar", 'do_completar', 'tryton-ok', default=True),
        ],
    )
    do_completar = StateTransition()

    def transition_do_completar(self):
        pool = Pool()
        Contrato = pool.get('contratos_procuraduria.contrato')
        Contrato.completar_por_numero(self.start.numero_contrato)
        return 'end'
