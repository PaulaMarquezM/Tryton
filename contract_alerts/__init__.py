from trytond.pool import Pool
from .models.alert_config import AlertConfig, Cron


def register():
    Pool.register(
        Cron,
        AlertConfig,
        module='contract_alerts',
        type_='model',
    )
