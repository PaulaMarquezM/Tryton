import unittest
from trytond.tests.test_tryton import ModuleTestCase


class ContractAlertsTestCase(ModuleTestCase):
    "Contract Alerts module tests"
    module = 'contract_alerts'


def suite():
    suite = unittest.TestSuite()
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(
        ContractAlertsTestCase))
    return suite
