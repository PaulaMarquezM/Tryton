from setuptools import setup, find_packages

setup(
    name='trytond_contract_alerts',
    version='7.2.0',
    description='Contract Alerts module for Tryton',
    packages=['contract_alerts', 'contract_alerts.tests'],
    package_data={
        'contract_alerts': ['tryton.cfg', '*.xml', 'locale/*.po'],
    },
    install_requires=[
        'trytond>=7.2,<7.3',
    ],
    entry_points={
        'trytond.modules': [
            'contract_alerts = contract_alerts',
        ],
    },
)
