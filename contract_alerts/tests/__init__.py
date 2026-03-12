import unittest
from .test_module import suite as module_suite


def suite():
    suite = unittest.TestSuite()
    suite.addTests(module_suite())
    return suite
