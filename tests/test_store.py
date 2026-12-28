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

    def test_existing_products_table_migrates_condition_without_losing_rows(self):
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        try:
            db = sqlite3.connect(path)
            db.execute('''CREATE TABLE products(
                id INTEGER PRIMARY KEY,name TEXT NOT NULL,sku TEXT,category TEXT,retailer TEXT,url TEXT,
                buy_price REAL NOT NULL DEFAULT 0,quantity INTEGER NOT NULL DEFAULT 1,
                fee_pct REAL NOT NULL DEFAULT 13.25,fee_fixed REAL NOT NULL DEFAULT 0,
                outbound_shipping REAL NOT NULL DEFAULT 0,min_profit REAL NOT NULL DEFAULT 25,
                min_roi REAL NOT NULL DEFAULT 20,min_comps INTEGER NOT NULL DEFAULT 5,
                max_comp_age INTEGER NOT NULL DEFAULT 30,created_at TEXT NOT NULL)''')
            db.execute("INSERT INTO products(name,created_at) VALUES('Legacy product','2026-01-01')")
            db.commit(); db.close()
            migrated = Store(path)
            try:
                product = migrated.product(1)
                self.assertEqual(product['name'], 'Legacy product')
                self.assertEqual(product['condition'], '')
                migrated.add_product(('New product','','','','',10,1,13.25,0,0,25,20,5,30,'Sealed'))
                self.assertEqual(migrated.products()[0]['condition'], 'Sealed')
            finally:
                migrated.db.close()
        finally:
            os.unlink(path)

    def test_duplicate_comparable_is_not_inserted_twice(self):
        row=(self.pid,'2026-12-20','eBay',100,5,'New',1,'https://example.com/sale')
        self.assertTrue(self.store.add_comp(row))
        self.assertFalse(self.store.add_comp(row))
        self.assertEqual(len(self.store.comps(self.pid)),1)

    def test_condition_and_exact_match_are_part_of_comparable_identity(self):
        new_sale=(self.pid,'2026-12-20','eBay',100,5,'New',1,'')
        used_sale=(self.pid,'2026-12-20','eBay',100,5,'Used - Good',1,'')
        review_sale=(self.pid,'2026-12-20','eBay',100,5,'New',0,'')
        self.assertTrue(self.store.add_comp(new_sale))
        self.assertFalse(self.store.add_comp(new_sale))
        self.assertTrue(self.store.add_comp(used_sale))
        self.assertTrue(self.store.add_comp(review_sale))
        self.assertEqual(len(self.store.comps(self.pid)),3)

    def test_batch_import_skips_existing_and_internal_duplicates(self):
        row=(self.pid,'2026-12-20','eBay',100,5,'New',1,'https://example.com/sale')
        rows=[row,row,(self.pid,'2026-12-21','eBay',110,5,'New',1,'https://example.com/sale2')]
        self.assertEqual(self.store.add_comps_batch(rows),2)
        self.assertEqual(self.store.add_comps_batch(rows),0)
        self.assertEqual(len(self.store.comps(self.pid)),2)

    def test_feed_items_migrate_match_metadata_and_allow_manual_correction(self):
        self.store.add_feed('Deals','https://example.com/feed.xml')
        feed_id=self.store.feeds()[0]['id']
        self.assertTrue(self.store.add_feed_item(feed_id,'Test item deal','https://example.com/item/1','2026-06-01','',8.5))
        item=self.store.feed_items()[0]
        self.assertIsNone(item['matched_product_id'])
        self.store.update_feed_match(item['id'],self.pid,0.94,'manual')
        corrected=self.store.feed_items()[0]
        self.assertEqual(corrected['matched_product_id'],self.pid)
        self.assertEqual(corrected['match_method'],'manual')
        self.assertEqual(corrected['matched_product_name'],'Test item')

    def test_feed_items_deduplicate_same_url_across_sources(self):
        self.store.add_feed('First','https://example.com/first.xml')
        first=self.store.feeds()[0]['id']
        self.store.add_feed('Second','https://example.com/second.xml')
        second=self.store.feeds()[0]['id']
        self.assertTrue(self.store.add_feed_item(first,'Deal','https://example.com/item/1','2026-06-01','',8.5))
        self.assertFalse(self.store.add_feed_item(second,'Deal repost','https://EXAMPLE.com/item/1','2026-06-02','',9.5))
        self.assertEqual(len(self.store.feed_items()),1)

    def test_comparables_retain_entry_source_and_timestamp(self):
        self.assertTrue(self.store.add_comp((self.pid,'2026-06-01','eBay',100,5,'New',1,'https://example.com/sold/1')))
        manual=self.store.comps(self.pid)[0]
        self.assertEqual(manual['source_type'],'manual')
        self.assertTrue(manual['source_checked_at'])
        batch=(self.pid,'2026-06-02','eBay',110,0,'New',1,'https://example.com/sold/2')
        self.assertEqual(self.store.add_comps_batch([batch]),1)
        csv_row=next(comp for comp in self.store.comps(self.pid) if comp['sold_date']=='2026-06-02')
        self.assertEqual(csv_row['source_type'],'csv')
        self.assertTrue(csv_row['source_checked_at'])

if __name__ == '__main__':
    unittest.main()
