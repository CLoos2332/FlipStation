import unittest
import sqlite3
import tempfile
import os
from flipstation import Store
from version import UPDATE_REPOSITORY

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(':memory:')
        self.store.add_product(('Test item','SKU-1','Collectible','Retailer','https://example.com',10,1,13.25,0,0,25,20,5,30))
        self.pid = self.store.products()[0]['id']

    def tearDown(self):
        self.store.db.close()


    def test_existing_blank_update_repository_is_migrated(self):
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        try:
            db = sqlite3.connect(path)
            db.execute('CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            db.execute("INSERT INTO settings VALUES ('update_repo','')")
            db.commit()
            db.close()
            migrated = Store(path)
            try:
                self.assertEqual(migrated.setting('update_repo'), UPDATE_REPOSITORY)
            finally:
                migrated.db.close()
        finally:
            os.unlink(path)

    def test_duplicate_comparable_is_not_inserted_twice(self):
        row=(self.pid,'2026-12-20','eBay',100,5,'New',1,'https://example.com/sale')
        self.assertTrue(self.store.add_comp(row))
        self.assertFalse(self.store.add_comp(row))
        self.assertEqual(len(self.store.comps(self.pid)),1)

    def test_batch_import_skips_existing_and_internal_duplicates(self):
        row=(self.pid,'2026-12-20','eBay',100,5,'New',1,'https://example.com/sale')
        rows=[row,row,(self.pid,'2026-12-21','eBay',110,5,'New',1,'https://example.com/sale2')]
        self.assertEqual(self.store.add_comps_batch(rows),2)
        self.assertEqual(self.store.add_comps_batch(rows),0)
        self.assertEqual(len(self.store.comps(self.pid)),2)

if __name__ == '__main__':
    unittest.main()
