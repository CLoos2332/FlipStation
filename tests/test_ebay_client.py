import unittest
from unittest.mock import patch
import ebay_client

class EbayClientTests(unittest.TestCase):
    @patch('ebay_client._request')
    def test_token_exchange(self, request):
        request.return_value = {'access_token':'test-token'}
        self.assertEqual(ebay_client.get_app_token('id','secret'),'test-token')
        args=request.call_args
        self.assertIn('Authorization',args.args[2])

    @patch('ebay_client._request')
    def test_active_listing_normalization(self, request):
        request.return_value = {'itemSummaries':[{
            'title':'Sealed collectible box', 'price':{'value':'100.00','currency':'USD'},
            'shippingOptions':[{'shippingCost':{'value':'8.50'}}],
            'condition':'New', 'itemWebUrl':'https://www.ebay.com/itm/123', 'itemId':'v1|123|0'
        }]}
        rows=ebay_client.search_active_listings('token','collectible box')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['price'],100.0)
        self.assertEqual(rows[0]['shipping'],8.5)
        self.assertEqual(rows[0]['url'],'https://www.ebay.com/itm/123')


    @patch('ebay_client._request')
    def test_missing_shipping_is_unknown_not_free(self, request):
        request.return_value = {'itemSummaries':[{'title':'Item','price':{'value':'10','currency':'USD'},'itemWebUrl':'https://www.ebay.com/itm/1'}]}
        rows=ebay_client.search_active_listings('token','item')
        self.assertIsNone(rows[0]['shipping'])


    @patch('ebay_client._request')
    def test_non_us_currency_is_preserved(self, request):
        request.return_value = {'itemSummaries':[{'title':'Item','price':{'value':'10','currency':'CAD'},'shippingOptions':[{'shippingCostType':'FREE'}]}]}
        rows=ebay_client.search_active_listings('token','item')
        self.assertEqual(rows[0]['currency'],'CAD')
        self.assertEqual(rows[0]['shipping'],0.0)

    @patch('ebay_client._request')
    def test_empty_search_response_returns_empty_list(self, request):
        request.return_value = {}
        self.assertEqual(ebay_client.search_active_listings('token','nothing'), [])


    @patch('ebay_client._request')
    def test_search_deduplicates_and_sorts_by_known_landed_cost(self, request):
        request.return_value = {'itemSummaries': [
            {'itemId':'unknown','title':'Unknown shipping','price':{'value':'5','currency':'USD'},'itemWebUrl':'https://www.ebay.com/itm/unknown'},
            {'itemId':'higher','title':'Higher total','price':{'value':'20','currency':'USD'},'shippingOptions':[{'shippingCost':{'value':'5'}}],'itemWebUrl':'https://www.ebay.com/itm/higher'},
            {'itemId':'lower','title':'Lower total','price':{'value':'22','currency':'USD'},'shippingOptions':[{'shippingCost':{'value':'1'}}],'itemWebUrl':'https://www.ebay.com/itm/lower'},
            {'itemId':'lower','title':'Duplicate','price':{'value':'1','currency':'USD'},'shippingOptions':[{'shippingCostType':'FREE'}],'itemWebUrl':'https://www.ebay.com/itm/lower'},
        ]}
        rows=ebay_client.search_active_listings('token','item')
        self.assertEqual([r['item_id'] for r in rows], ['lower','higher','unknown'])
        self.assertEqual(rows[0]['total_price'],23.0)
        self.assertIsNone(rows[-1]['total_price'])

    @patch('ebay_client._request')
    def test_search_discards_invalid_prices_and_unsafe_urls(self, request):
        request.return_value = {'itemSummaries': [
            {'title':'Bad price','price':{'value':'NaN','currency':'USD'}},
            {'title':'Valid','price':{'value':'10','currency':'USD'},'itemWebUrl':'javascript:alert(1)'},
        ]}
        rows=ebay_client.search_active_listings('token','item')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['url'],'')

    def test_empty_query_is_rejected_before_network_call(self):
        with self.assertRaisesRegex(ebay_client.EbayAPIError,'Enter a product'):
            ebay_client.search_active_listings('token','  ')

if __name__ == '__main__':
    unittest.main()
