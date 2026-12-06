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
