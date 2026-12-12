# Tel Aviv Table

A web app for comparing published food and coffee prices between Allenby and Jabotinsky, from the seafront to Ibn Gabirol.

Run from this directory with Python 3:

```sh
python server.py
```

The checked-in catalog includes OpenStreetMap venue records and reviewed dish prices from three restaurant-published PDFs. The map uses MapLibre and OpenFreeMap and needs network access. Distances are straight-line estimates. Venue boundaries are approximate. A restaurant can be listed even when its menu has not been processed.

## Updating the catalog

- Store public OpenStreetMap XML tiles for the pilot in `work/osm/`. The importer selects in-area food-related features and deduplicates matching nearby names.
- Add restaurant branches with independently confirmed coordinates to `data/branches.tsv`. Keep source-specific variations of one dish as separate offers.
- For restaurant-published text PDFs with shekel symbols, run `python scripts/menu_candidates.py <PDF path or HTTPS URL>` and review the resulting TSV. Image menus and other layouts require manual transcription or separate extraction.
- Append reviewed rows to `data/menus.tsv` and give new sources a URL in `scripts/build_catalog.py`. The columns are branch ID, source key, dish name, category, search aliases, semicolon-separated portion/price pairs (such as `small=14;large=16`), and optional availability note.
- Run `python scripts/build_catalog.py` to regenerate `public/catalog.json`. Keep the source tiles on hand during a rebuild to retain the OSM venue list.

Menu prices are observed on the linked source. A check date records the review of the published menu and does not confirm a restaurant is still charging that price.

Menu uploads are stored in `work/contributions.sqlite3`. Contributed rows are labeled in search. A menu-only upload is retained for later transcription. The preview uses the environment owner's access controls.

`data/online-branches.tsv` and `data/online-menus.tsv` hold reviewed branch matches and priced items from Israel.com's menu index. They retain the original observation date stated by the source and distinguish delivery, dine-in, online ordering, retail, and prices whose ordering channel is unspecified. These are dated selections of published items. Current availability and full menu coverage may differ.

The expanded menu index also includes items from restaurant-published Plaza Café and Rova PDFs, public Ontopo menus, and dated Tafritiya menu snapshots. Archived prices reflect the published observation date. They may differ from current prices and availability.

For imports, use July 1, 2025 as the menu cutoff. If a menu or review has a publication date, check that date before adding rows. An archive check date does not make an older menu eligible. For a live venue menu with no edition date, record when its posted prices were observed and label it as a snapshot. The catalog builder checks the recorded dates for imported prices.

The app displays English labels. The original Hebrew menu and venue labels remain searchable. Add any new Hebrew display strings to `data/english-labels.json` before rebuilding the catalog. Uploaded files may be in Hebrew. Use English for the item names, categories, and portions entered with an upload.

## Representative comparison rules

The browser applies `public/curation.js` to the raw catalog and community contributions. Original menu rows remain unchanged. The conservative classifier excludes sides, condiments, children's portions, desserts, non-alcoholic drinks and ambiguous generic mains; price floors are screening heuristics, not proof of portion size. It selects basic and premium items per venue, food/drink category, known serving format and exact source channel, plus a representative complete meal. Pizza sizes, beer sizes and wine glass/bottle are separated. Unspecified portions are not inferred. A premium item is a higher-priced distinct item, not a quality assessment.

Coffee is grouped into a single venue card for cappuccino, single espresso and iced coffee, with missing prices left blank and each available price retaining its source channel and date. The card sorts by the lowest matching price; a coffee-specific query sorts using that matching coffee price. The Places tab ranks venues using the median ratio of their basic dine-in prices to other venues of the same listed type, category and serving format. At least three other venues per benchmark and two comparable prices per venue are required. Ratios below 0.85 or above 1.15 are labeled below or above peers. Delivery and other price channels are excluded from the rating but remain searchable. This is an indicative affordability estimate, not a comprehensive restaurant bill or a quality rating. Venue types are broad OSM classifications.

Review ambiguous exclusions and mislabeled imports periodically; no automatic name-based classifier can reliably infer every portion or distinguish every starter from a main.

## Development quality and upload security

Run `npm test` for menu-selection regression tests, `npm run check` for JavaScript syntax, and `python -m unittest discover -s tests -p 'test_*.py' -v` for Python endpoint tests. GitHub Actions runs these checks on pull requests and main-branch commits. No frontend build tools or third-party packages are required.

**Public menu uploading is disabled by default.** Previously the public `POST /menus` endpoint accepted anonymous files and prices, which allowed malicious uploads and disk exhaustion. To permit **administrator-only** uploads, set a strong random `MENU_UPLOAD_KEY` environment secret in Render or the local process. The upload button then appears and prompts for the key, which is submitted over HTTPS in the `X-Upload-Key` request header (not saved in browser storage). Never add the key to source control or expose it in a public page. Without the key, `POST /menus` returns HTTP 403 and the button stays hidden.

Uploads still need moderation, storage quotas and production abuse monitoring before they can be enabled for the public at large. Admin credentials provide a short-term safety boundary, not public-upload infrastructure. Configure a single origin with HTTPS and avoid embedding the admin key in public JavaScript.

The current app is a small Python API plus dependency-free browser JavaScript. That is appropriate for its prototype scale; a React/Next.js rewrite would add complexity without fixing data quality. Before a much larger import, add import validation, repeatable venue-ID matching, quality audits and eventually map marker clustering.
