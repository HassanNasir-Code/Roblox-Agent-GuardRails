import unittest
from scripts.check import violations

class GuardrailTests(unittest.TestCase):
    def test_direct_access_rejected(self):
        self.assertTrue(violations('src/Quest.luau', 'game:GetService("DataStoreService")', []))
    def test_owner_allowed(self):
        self.assertFalse(violations('src/Data.luau', "game:GetService('DataStoreService')", ['src/Data.luau']))
    def test_normal_code_allowed(self):
        self.assertFalse(violations('src/Quest.luau', 'DataService:Load(player)', []))
