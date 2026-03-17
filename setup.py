from setuptools import setup, find_packages

setup(
    name='trytond_procuraduria',
    version='7.2.0',
    description='Módulos de Procuraduría para Tryton',
    packages=[
        'contract_alerts',
        'contract_alerts.tests',
        'contratos_procuraduria',
        'contratos_procuraduria.models',
        'contratos_procuraduria.wizard',
    ],
    package_data={
        'contract_alerts': ['tryton.cfg', '*.xml', 'view/*.xml', 'locale/*.po'],
        'contratos_procuraduria': [
            'tryton.cfg', '*.xml', 'view/*.xml', 'demo.xml',
        ],
    },
    install_requires=[
        'trytond>=7.2,<7.3',
    ],
    entry_points={
        'trytond.modules': [
            'contract_alerts = contract_alerts',
            'contratos_procuraduria = contratos_procuraduria',
        ],
    },
)
