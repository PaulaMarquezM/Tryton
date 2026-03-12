from trytond.pool import Pool
from .contract_alert import ContractAlert
from .alert_config import AlertConfig


def register():
    Pool.register(
        ContractAlert,
        AlertConfig,
        module='contract_alerts',
        type_='model',
    )
