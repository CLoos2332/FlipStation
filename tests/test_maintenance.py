import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from maintenance import preview_cache_clear, clear_cache


class CacheClearTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.app = self.root / 'FlipStation'
        self.data = self.root / 'LocalAppData' / 'FlipStation'
        self.app.mkdir()
        self.data.mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, path, content=b'x'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_preview_finds_cache_and_verified_duplicate(self):
        self.write(self.app / '__pycache__' / 'module.pyc', b'bytecode')
        self.write(self.app / 'assets' / 'copy-a.bin', b'identical')
        self.write(self.app / 'assets' / 'copy-b.bin', b'identical')
        result = preview_cache_clear(self.app, self.data)
        self.assertEqual(result['cache_files'], 1)
        self.assertEqual(result['duplicate_files'], 1)
        self.assertEqual(result['files'], 2)

    def test_preview_reports_when_bounded_scan_is_truncated(self):
        for index in range(3):
            self.write(self.app / f'item-{index:04}.txt', str(index).encode())
        with patch('maintenance.MAX_SCAN_FILES', 2):
            result = preview_cache_clear(self.app, self.data)
        self.assertTrue(result['scan_limited'])

    def test_cleanup_removes_cache_and_one_duplicate_only(self):
        cache = self.write(self.app / '__pycache__' / 'module.pyc', b'bytecode')
        first = self.write(self.app / 'assets' / 'copy-a.bin', b'identical')
        second = self.write(self.app / 'assets' / 'copy-b.bin', b'identical')
        result = clear_cache(self.app, self.data)
        self.assertFalse(cache.exists())
        self.assertTrue(first.exists())
        self.assertNotEqual(first.exists(), second.exists())
        self.assertEqual(result['removed_count'], 2)
        self.assertEqual(result['bytes_removed'], len(b'bytecode') + len(b'identical'))

    def test_user_database_credentials_and_settings_are_preserved(self):
        db = self.write(self.data / 'flipstation.db', b'database')
        creds = self.write(self.data / 'ebay_credentials.dpapi', b'secret')
        settings = self.write(self.app / 'settings.json', b'{"safe":true}')
        result = clear_cache(self.app, self.data)
        self.assertTrue(db.exists())
        self.assertTrue(creds.exists())
        self.assertTrue(settings.exists())
        self.assertEqual(result['removed_count'], 0)

    def test_required_scripts_and_hidden_files_are_preserved(self):
        required = self.write(self.app / 'flipstation.py', b'important source')
        launcher = self.write(self.app / 'Run_FlipStation.bat', b'@echo off')
        hidden = self.write(self.app / '.env', b'PRIVATE=1')
        result = clear_cache(self.app, self.data)
        self.assertTrue(required.exists())
        self.assertTrue(launcher.exists())
        self.assertTrue(hidden.exists())
        self.assertEqual(result['removed_count'], 0)

    def test_new_business_modules_are_protected_from_cache_clear(self):
        inventory = self.write(self.app / 'inventory.py', b'inventory records')
        scoring = self.write(self.app / 'deal_scoring.py', b'deal score logic')
        result = clear_cache(self.app, self.data)
        self.assertTrue(inventory.exists())
        self.assertTrue(scoring.exists())
        self.assertEqual(result['removed_count'], 0)

    def test_backup_and_old_version_folders_are_never_touched(self):
        backup = self.write(self.app / 'FlipStation-backups' / 'old.bin', b'backup')
        old = self.write(self.app / 'FlipStation_v0.7.1' / 'old.bin', b'old build')
        self.write(self.app / 'FlipStation-backups' / 'temp.tmp', b'temp')
        self.write(self.app / 'FlipStation_v0.7.1' / 'temp.tmp', b'temp')
        clear_cache(self.app, self.data)
        self.assertTrue(backup.exists())
        self.assertTrue(old.exists())
        self.assertTrue((backup.parent / 'temp.tmp').exists())
        self.assertTrue((old.parent / 'temp.tmp').exists())

    def test_non_identical_files_are_never_duplicates(self):
        a = self.write(self.app / 'assets' / 'a.bin', b'first')
        b = self.write(self.app / 'assets' / 'b.bin', b'second')
        result = clear_cache(self.app, self.data)
        self.assertTrue(a.exists())
        self.assertTrue(b.exists())
        self.assertEqual(result['removed_count'], 0)


if __name__ == '__main__':
    unittest.main()
