import unittest
from unittest.mock import patch
import urllib.error
import tempfile
import zipfile
from pathlib import Path
from update_helper import safe_extract
from updater import parse_version, is_newer, check_latest_release, NoPublishedReleaseError
from version import VERSION, BUILD_LABEL, UPDATE_REPOSITORY

class UpdaterVersionTests(unittest.TestCase):
    def test_single_source_build_version(self):
        self.assertEqual(VERSION, '0.8.1')
        self.assertEqual(BUILD_LABEL, 'v0.8.1')
        self.assertEqual(UPDATE_REPOSITORY, 'CLoos2332/FlipStation')

    def test_version_ordering(self):
        self.assertTrue(is_newer('v0.6.2', '0.6.0'))
        self.assertTrue(is_newer('0.7.0', '0.6.99'))
        self.assertFalse(is_newer('0.6.0', '0.6.0'))
        self.assertFalse(is_newer('0.5.99', '0.6.0'))

    def test_archive_staging_requires_single_application_root(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'ok.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/flipstation.py', '# app')
                zf.writestr('FlipStation/version.py', 'VERSION=\"0.7.0\"')
                zf.writestr('FlipStation/Run_FlipStation.bat', '@echo off')
                zf.writestr('FlipStation/update_helper.py', '# helper')
                zf.writestr('FlipStation/inventory.py', '# inventory')
                zf.writestr('FlipStation/deal_scoring.py', '# scores')
                zf.writestr('FlipStation/feed_matching.py', '# feed matcher')
            staged = safe_extract(archive, Path(td) / 'stage', '0.7.0')
            self.assertEqual(staged.name, 'FlipStation')
            self.assertTrue((staged / 'flipstation.py').exists())

    def test_archive_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'bad.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('../escape.txt', 'bad')
                zf.writestr('FlipStation/flipstation.py', '# app')
            with self.assertRaises(RuntimeError):
                safe_extract(archive, Path(td) / 'stage')

    def test_archive_requires_inventory_and_scoring_modules(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'incomplete.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/flipstation.py', '# app')
                zf.writestr('FlipStation/version.py', 'VERSION="0.9.0"')
                zf.writestr('FlipStation/Run_FlipStation.bat', '@echo off')
                zf.writestr('FlipStation/update_helper.py', '# helper')
            with self.assertRaisesRegex(RuntimeError, 'missing required'):
                safe_extract(archive, Path(td) / 'stage')

    def test_current_application_tree_passes_package_validation(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'FlipStation-current.zip'
            with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zf:
                for path in root.rglob('*'):
                    if not path.is_file() or '.git' in path.parts or '__pycache__' in path.parts:
                        continue
                    zf.write(path, Path('FlipStation') / path.relative_to(root))
            staged = safe_extract(archive, Path(td) / 'stage', VERSION)
            self.assertTrue((staged / 'inventory.py').is_file())
            self.assertTrue((staged / 'deal_scoring.py').is_file())
            self.assertTrue((staged / 'feed_matching.py').is_file())


    def test_archive_version_must_match_release_tag(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'mismatch.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/flipstation.py', '# app')
                zf.writestr('FlipStation/version.py', 'VERSION=\"0.9.0\"')
                zf.writestr('FlipStation/Run_FlipStation.bat', '@echo off')
                zf.writestr('FlipStation/update_helper.py', '# helper')
                zf.writestr('FlipStation/inventory.py', '# inventory')
                zf.writestr('FlipStation/deal_scoring.py', '# scores')
                zf.writestr('FlipStation/feed_matching.py', '# feed matcher')
            with self.assertRaisesRegex(RuntimeError, 'Release tag says'):
                safe_extract(archive, Path(td) / 'stage', '0.7.0')


    @patch('updater._read_url', side_effect=[urllib.error.HTTPError('https://api.github.com/releases/latest', 404, 'Not Found', {}, None), b'{"full_name":"CLoos2332/FlipStation"}'])
    def test_missing_first_release_is_reported_clearly(self, _mock_read):
        with self.assertRaisesRegex(NoPublishedReleaseError, 'No stable FlipStation release has been published yet'):
            check_latest_release('CLoos2332/FlipStation')


    @patch('updater._read_url')
    def test_latest_404_verifies_repository_before_no_release(self, read):
        read.side_effect = [urllib.error.HTTPError('https://api.github.com/releases/latest', 404, 'Not Found', {}, None), b'{"full_name":"CLoos2332/FlipStation"}']
        with self.assertRaises(NoPublishedReleaseError):
            check_latest_release('CLoos2332/FlipStation')
        self.assertEqual(read.call_count, 2)

    @patch('updater._read_url')
    def test_inaccessible_repository_is_not_misreported_as_no_release(self, read):
        read.side_effect = [urllib.error.HTTPError('https://api.github.com/releases/latest', 404, 'Not Found', {}, None), urllib.error.HTTPError('https://api.github.com/repos/x/y', 404, 'Not Found', {}, None)]
        with self.assertRaisesRegex(RuntimeError, 'could not find or access'):
            check_latest_release('x/y')


    def test_archive_with_normal_directory_entries_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'dirs.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/', '')
                zf.writestr('FlipStation/assets/', '')
                zf.writestr('FlipStation/flipstation.py', '# app')
                zf.writestr('FlipStation/version.py', 'VERSION="0.7.1"')
                zf.writestr('FlipStation/Run_FlipStation.bat', '@echo off')
                zf.writestr('FlipStation/update_helper.py', '# helper')
                zf.writestr('FlipStation/inventory.py', '# inventory')
                zf.writestr('FlipStation/deal_scoring.py', '# scores')
                zf.writestr('FlipStation/feed_matching.py', '# feed matcher')
            staged = safe_extract(archive, Path(td) / 'stage', '0.7.1')
            self.assertTrue((staged / 'assets').is_dir())

    def test_archive_rejects_windows_alternate_data_streams(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'ads.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/flipstation.py:payload', 'bad')
            with self.assertRaisesRegex(RuntimeError, 'unsafe path'):
                safe_extract(archive, Path(td) / 'stage')

    def test_archive_rejects_windows_reserved_device_names(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / 'device.zip'
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr('FlipStation/NUL.txt', 'bad')
            with self.assertRaisesRegex(RuntimeError, 'unsafe path'):
                safe_extract(archive, Path(td) / 'stage')

    def test_version_parser_rejects_untrusted_labels(self):
        with self.assertRaises(ValueError):
            parse_version('latest')
        with self.assertRaises(ValueError):
            parse_version('../0.7.0')


    def test_brand_icon_assets_are_bundled_and_valid(self):
        root = Path(__file__).resolve().parents[1]
        png = root / 'FlipStation_icon.png'
        ico = root / 'FlipStation.ico'
        self.assertTrue(png.is_file())
        self.assertTrue(ico.is_file())
        self.assertGreater(png.stat().st_size, 10_000)
        self.assertGreater(ico.stat().st_size, 10_000)
        self.assertTrue((root / 'Refresh_Desktop_Shortcut.ps1').is_file())
        header = ico.read_bytes()[:6]
        self.assertEqual(header[:4], b'\x00\x00\x01\x00')
        self.assertGreaterEqual(int.from_bytes(header[4:6], 'little'), 5)
        shortcut = (root / 'Create_Desktop_Shortcut.bat').read_text(encoding='utf-8')
        self.assertIn('Refresh_Desktop_Shortcut.ps1', shortcut)
        self.assertIn('FlipStation.ico', (root / 'Refresh_Desktop_Shortcut.ps1').read_text(encoding='utf-8'))
        self.assertIn('FlipStation.lnk', (root / 'Refresh_Desktop_Shortcut.ps1').read_text(encoding='utf-8'))
        self.assertIn('refresh_desktop_shortcut(install_dir, write)', (root / 'update_helper.py').read_text(encoding='utf-8'))

    def test_update_toolbar_and_version_are_present_in_application(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / 'flipstation.py').read_text(encoding='utf-8')
        self.assertIn('CHECK FOR UPDATES', source)
        self.assertIn('self.update_button=self.btn', source)
        self.assertIn('Installed build {BUILD_LABEL}', source)
        self.assertIn('self.after(1200,self.ensure_desktop_shortcut)', source)
        self.assertIn('shortcut_icon_version', source)
        self.assertIn("'bg':'#0B1220'", source)

if __name__ == '__main__':
    unittest.main()
