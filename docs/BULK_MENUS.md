# Importing 2,000 priced menus

**Target:** 2,000 distinct, physically located Tel Aviv-Yafo establishments
with at least one representative FOOD main/complete meal, a documented price
source, and a valid observation date. Count venues, not returned dish rows.

There is no Apify token or third-party dataset in this repository. Do not
claim the target is achieved merely because a scraper was configured. This
pipeline deliberately does not purchase or scrape anything.

## Economics, trials, and safeguards

- [10bis Apify actor](https://apify.com/teodor_banea/10bis-restaurant-menu-scraper):
  advertised from $2 / 1,000 returned dish rows, plus startup. For 2,000
  restaurants and 30 dishes per restaurant, roughly $120 in dish fees.
  Its first N items per restaurant may omit qualifying mains. Use it for
  high-confidence supplemental coverage, NOT the entire $30 bulk run.
- [Wolt Apify actor](https://apify.com/ahmed_jasarevic/wolt-scraper):
  advertised $1 / 1,000 venues plus $0.20 / 1,000 dishes, plus any proxy
  costs. Hypothetical 2,000 venues and 80,000 dish rows: ~$18 before other
  costs. This actor specifically warns of HTTP 429 rate limiting without a
  proxy. Its true coverage and costs **must be tested** before scaling.
- Hard total spend ceiling: **$30**. Suggested caps: up to $2 combined
  pilots, up to $20 volume, up to $5 10bis supplementation, $3 buffer.
  These are planning caps, not an automatic or prepaid commitment.
- Check the source provider's right to reuse/publish in a commercial app.
  Paying Apify does NOT automatically grant redistribution permission.
  The importer requires `--rights-confirmed` before writing build inputs.

## Wolt: quick full-menu pilot

Open the actor's Input JSON editor:

```json
{
  "cities": "tel-aviv",
  "maxVenues": 10,
  "geoGridPoints": 0,
  "includeMenu": true,
  "includeOpeningHours": false,
  "maxItemsPerVenue": 0,
  "menuItemsDatasetName": "menus"
}
```

Keep the actor's proxy enabled where needed; set a **maximum run charge**
before starting. Check the actual address, country, location and number of
qualifying food mains for each returned venue. Do not infer coverage from the
number of menu item rows.

Export both datasets as JSON (not just one):
1. Default dataset: **one venue per row**, includes `venueId`, coordinates,
   address and original URL. Save to `work/wolt-venues.json`.
2. Named `menus` dataset: **one dish per row**, includes `venueId`, item
   id, price, category and timestamp. Save to `work/wolt-menus.json`.

Once the pilot validates actual output/cost, expand `maxVenues` (e.g. to
2,500) and use small `geoGridPoints` to cover the city. Delivery reach
does **not** establish a physical Tel Aviv address. Disable opening-hours
extraction for this pass.

## 10bis: supplemental pilot

```json
{
  "locations": [
    "Tel Aviv-Yafo",
    "Dizengoff 50, Tel Aviv",
    "Ibn Gabirol 100, Tel Aviv",
    "Allenby 80, Tel Aviv",
    "Yefet 30, Tel Aviv-Yafo"
  ],
  "includeMenus": true,
  "bothLanguages": true,
  "includeModifiers": true,
  "includeGroceries": false,
  "onlyOpen": false,
  "includeDetails": false,
  "maxRestaurants": 30,
  "maxItemsPerRestaurant": 0,
  "maxItemsTotal": 1200
}
```

Save the dish dataset to `work/10bis-items.json`. **Also export the
`RESTAURANTS` key-value-store record** (NOT included in the menu dataset)
to `work/10bis-venues.json`. Import only after reviewing reuse permission.
The 10bis output does not advertise physical latitude/longitude. Do not
substitute a *delivery search location* for a restaurant's coordinates.

For 10bis, a reviewed geocoding/crosswalk JSON file may look like:

```json
{
  "12345": {"venueId": "osm-node-123"},
  "67890": {"lat": 32.08001, "lon": 34.77001}
}
```

The location must be verified from a legitimate location source. Unlocated
rows go to the rejection count and are not published.

## Run the ingestion locally or in an authorized Work environment

Dry-run checks don't modify the repository:

```sh
python scripts/import_apify_menus.py --provider wolt \
  --venues work/wolt-venues.json --items work/wolt-menus.json

python scripts/import_apify_menus.py --provider 10bis \
  --venues work/10bis-venues.json --items work/10bis-items.json \
  --geocodes work/10bis-crosswalk.json
```

After resolving the rejection report and verifying public reuse permission,
write cumulative, rebuildable imports:

```sh
python scripts/import_apify_menus.py --provider wolt \
  --venues work/wolt-venues.json --items work/wolt-menus.json \
  --apply --rights-confirmed

python scripts/build_catalog.py
node scripts/menu_coverage.mjs
npm test
python -m unittest discover -s tests -p 'test_*.py' -v
```

Repeat with 10bis to merge approved data. The importer merges by
`provider:storeId:productId`/item id, retains the freshest observed date,
matches existing venues only by verified external identity or *exact name
plus close coordinates*, rejects uncertain matches, and keeps every source
labelled **Delivery menu**. Raw prices and curated mains are different
coverage figures; the client selection layer controls what's displayed.

## Definition of done

- `venuesWithRepresentativeFoodMains >= 2000` in
  `node scripts/menu_coverage.mjs`;
- no unlocated, outside-city or unresolved duplicate venues included;
- unique stable source IDs, valid prices and dates; prices and source
  links traceable; delivery vs dine-in always separate;
- no source-licence or commercial reuse uncertainty;
- tests and rebuild check pass; map performance validated at full scale.

We should report exactly how many rows and venues are excluded due to missing
coordinates, missing price, mismatched city or uncertain matching. A venue
with coffee or sides only does **not** count toward the 2,000-food-menus goal.
