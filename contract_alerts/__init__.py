from trytond.pool import Pool
from .alert_config import AlertConfig


def register():
    Pool.register(
        AlertConfig,
        module='contract_alerts',
        type_='model',
    )
