import os
import unittest
from unittest.mock import patch
import startup

class StartupTests(unittest.TestCase):
    def test_missing_locations_are_empty(self):
        with patch.object(startup.winreg, 'OpenKey', side_effect=FileNotFoundError()), patch.object(startup.os, 'scandir', side_effect=FileNotFoundError()), patch.dict(os.environ, {'APPDATA': 'A', 'PROGRAMDATA': 'B'}):
            inventory = startup.read_startup()
        self.assertEqual(inventory.entries, [])
        self.assertEqual(inventory.errors, [])

    def test_access_errors_are_reported(self):
        with patch.object(startup.winreg, 'OpenKey', side_effect=PermissionError('denied')), patch.object(startup.os, 'scandir', side_effect=PermissionError('denied')), patch.dict(os.environ, {'APPDATA': 'A', 'PROGRAMDATA': 'B'}):
            inventory = startup.read_startup()
        self.assertEqual(len(inventory.errors), 5)

if __name__ == '__main__': unittest.main()
