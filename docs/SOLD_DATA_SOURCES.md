# Sold comparable data sources

## Supported automation

FlipStation's eBay Browse API integration retrieves current listings. It does not provide completed-sale history. eBay documents historical sold transactions through its Marketplace Insights API, but the API is a Limited Release and is not open to new users. The Browse API search endpoint returns current purchasable listings. FlipStation therefore does not treat Browse API responses or asking prices as confirmed sales.

Official documentation:

- [eBay Marketplace Insights API availability](https://developer.ebay.com/api-docs/buy/ref-buy-browse-filters.html) states the API is restricted and not open to new users.
- [eBay Buy APIs overview](https://developer.ebay.com/develop/get-started/get-started-on-a-buying-application) describes Marketplace Insights as a Limited Release API for eBay item sales history.
- [eBay Browse API search](https://developer.ebay.com/develop/api/buy) describes search over available item summaries and current listings.

Until eBay grants the application access to an authorized completed-sales endpoint, the application uses a manual review workflow:

1. Open eBay sold/completed search from Market Research.
2. Confirm each result is marked sold/completed, and inspect its exact item, condition, sale date, price, and buyer-paid shipping.
3. Add an individual sale in Sold Comparables or import a CSV. The import validates the full file before writing any rows.
4. Record the source listing URL when available. FlipStation stores the source type and the local date/time the record was entered or imported.
5. Review each row's exact-match, condition, recency, and outlier status. Only qualifying confirmed sold rows feed the estimate and score.

CSV columns:

```text
sold_date,marketplace,sold_price,buyer_shipping,condition,exact_match,url
2026-06-12,eBay,79.99,0,Used - Good,1,https://www.ebay.com/itm/example
```

Use one row per confirmed completed transaction. `exact_match` must be `1` or `0`; unknown or uncertain matches should be entered as `0` for review rather than counted. `buyer_shipping` may be zero when the source confirms free shipping. Keep currency consistently in USD; the importer does not perform currency conversion. Repeated source URLs are deduplicated across feeds; comparable rows are deduplicated by product, sale details, condition, match flag, and URL.

## Data integrity

- Active eBay listings stay separate from sold comparables and never count as sale evidence.
- Feed lead prices are unverified asking amounts. A lead score is provisional and uses that amount as a candidate acquisition cost only after a product match; it is not a confirmed checkout price or a completed sale.
- Manual and CSV records retain source type and a local entry/check timestamp. Legacy rows remain usable and are labeled as legacy records where no timestamp was stored.
- No page scraping or unsupported private endpoint is used to manufacture completed-sale results.
