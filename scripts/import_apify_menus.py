"""Stage Apify 10bis/Wolt exports as reproducible, source-linked catalog data.

No scraping, paid API calls, geocoding, or publication happen in this script.
Without --apply, it only prints a quality report. Running with --apply also
requires --rights-confirmed; use only for exports licensed for republication.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from food_categories import refine_category

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data/external-menu-catalog.json"
ALLOWED_HOSTS = {
    "10bis": ("10bis.co.il",),
    "wolt": ("wolt.com",),
}


def rows_from_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = next((data[key] for key in ("items", "restaurants", "venues", "data") if isinstance(data.get(key), list)), None)
        if rows is None:
            raise ValueError(f"No array of records in {path}")
    else:
        raise ValueError(f"Expected a JSON array or object containing an array: {path}")
    return [row for row in rows if isinstance(row, dict)]


def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def norm(value):
    return re.sub(r"[^\w]+", "", clean(value).casefold())


def valid_source(url, provider):
    try:
        parsed = urlsplit(clean(url))
    except ValueError:
        return ""
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    if any(parsed.hostname == h or parsed.hostname.endswith("." + h) for h in ALLOWED_HOSTS[provider]):
        return parsed.geturl()
    return ""


def city_ok(row):
    city = clean(row.get("city") or row.get("storeCity"))
    address = clean(row.get("address"))
    text = (city + " " + address).casefold()
    forbidden = ("ramat gan", "bat yam", "givatayim", "bnei brak", "holon", "רמת גן", "בת ים", "גבעתיים", "בני ברק", "חולון")
    if any(x in text for x in forbidden):
        return False
    return any(x in text for x in ("tel aviv", "tel-aviv", "tel aviv-yafo", "תל אביב", "תל-אביב", "יפו"))


def coordinates(row, location=None):
    location = location or {}
    try:
        lat = float(location.get("lat", location.get("latitude", row.get("latitude", row.get("lat")))))
        lon = float(location.get("lon", location.get("longitude", row.get("longitude", row.get("lon")))))
    except (ValueError, TypeError):
        return None
    # This box only detects obvious errors. The city label must also match,
    # and exact municipal-border verification remains a separate step.
    return (lat, lon) if math.isfinite(lat) and math.isfinite(lon) and 32.01 <= lat <= 32.17 and 34.72 <= lon <= 34.88 else None


def geo_distance_m(a, b):
    lat1, lon1 = math.radians(a["lat"]), math.radians(a["lon"])
    lat2, lon2 = math.radians(b["lat"]), math.radians(b["lon"])
    x = (lon2 - lon1) * math.cos((lat1 + lat2) / 2)
    y = lat2 - lat1
    return 6371000 * math.hypot(x, y)


def menu_category(name, section):
    section = clean(section).casefold()
    labels = (
        ("Extras", r"extras?|addons?|add[- ]?ons?|sides?|dressings?|sauces?|toppings?|condiments?"),
        ("Desserts", r"desserts?|sweet treats?"),
        ("Beer & cider", r"beers?|ciders?|draft|draught"),
        ("Wine", r"wines?|champagne|sparkling|red wines?|white wines?|rose|rosé"),
        ("Cocktails", r"cocktails?|mixed drinks?"),
        ("Spirits", r"spirits?|shots?|whisk(?:y|ey)|vodka|gin|tequila"),
        ("Coffee", r"coffees?|espresso|cappuccino"),
        ("Soft drinks", r"soft drinks?|sodas?|cold drinks?|water"),
        ("Pizza", r"pizzas?"), ("Burgers", r"burgers?"),
        ("Sushi", r"sushi|rolls?|maki"),
        ("Salads", r"salads?"), ("Pasta", r"pastas?"),
        ("Sandwiches", r"sandwiches?|panini|wraps?"),
        ("Eggs & breakfast", r"breakfast|eggs?|brunch"),
        ("Meal deals", r"meal deals?|combos?|lunch deals?|set menus?"),
        ("Starters", r"starters?|appeti[sz]ers?|small plates?"),
    )
    for label, pattern in labels:
        if re.search(r"\b(?:" + pattern + r")\b", section):
            return refine_category(name, label)
    return refine_category(name, "Mains")


def selected_price(item):
    # Price-from includes mandatory menu choices. Unknown required choices
    # are not an honest comparable price.
    price = item.get("price")
    if "priceFrom" in item:
        if item["priceFrom"] is not None:
            price = item["priceFrom"]
        elif item.get("hasOptions"):
            return None
    try:
        amount = float(price)
    except (TypeError, ValueError):
        return None
    return round(amount, 2) if math.isfinite(amount) and 0 < amount <= 10000 else None


def normalise(provider, venues, items, current, geocodes=None, previous=None):
    geocodes = geocodes or {}
    previous = previous or {"venues": [], "offers": []}
    known = {v["id"]: v for v in current.get("venues", []) + previous["venues"]}
    by_name = defaultdict(list)
    for v in known.values():
        for name in (v.get("name"), v.get("he")):
            if norm(name):
                by_name[norm(name)].append(v)
    imported_venues = {v["id"]: v for v in previous["venues"]}
    imported_offers = {v["externalKey"]: v for v in previous["offers"] if v.get("externalKey")}
    id_map = {}
    source_by_store = {}
    issues = Counter()
    collision_list = []
    for record in venues:
        key = clean(record.get("storeId") if provider == "10bis" else record.get("venueId"))
        if not key:
            issues["missing_store_id"] += 1
            continue
        if (provider == "10bis" and record.get("businessType") == "grocery") or (provider == "wolt" and record.get("productLine", "restaurant") != "restaurant"):
            issues["not_restaurant"] += 1
            continue
        if not city_ok(record):
            issues["outside_or_unverified_city"] += 1
            continue
        name = clean(record.get("nameEnglish") or record.get("name"))
        name_he = clean(record.get("nameHebrew") or "")
        if re.search("[\u0590-\u05ff]", name) or not name:
            issues["missing_english_venue_name"] += 1
            continue
        geo = geocodes.get(key, {})
        linked_id = geo.get("venueId") if isinstance(geo, dict) else None
        if linked_id and linked_id in known:
            point = (known[linked_id]["lat"], known[linked_id]["lon"])
        else:
            point = coordinates(record, geo if isinstance(geo, dict) else None)
        if point is None:
            issues["missing_verified_coordinates"] += 1
            continue
        lat, lon = point
        url = valid_source(record.get("url") or record.get("sourceUrl"), provider)
        if not url:
            issues["invalid_restaurant_url"] += 1
            continue
        if linked_id and linked_id not in known:
            issues["unknown_crosswalk_venue"] += 1
            continue
        if not linked_id:
            point_row = {"lat": lat, "lon": lon}
            matches = [v for v in by_name.get(norm(name), []) + by_name.get(norm(name_he), [])
                       if geo_distance_m(v, point_row) <= 60]
            matches = {v["id"]: v for v in matches}
            if len(matches) == 1:
                linked_id = next(iter(matches))
            elif len(matches) > 1:
                issues["ambiguous_duplicate"] += 1
                collision_list.append({"storeId": key, "name": name, "nearbyIds": sorted(matches)})
                continue
        venue_id = linked_id or f"{provider}-{re.sub('[^a-zA-Z0-9_-]', '-', key)[:100]}"
        id_map[key] = venue_id
        source_by_store[key] = url
        if venue_id not in known:
            row = {
                "id": venue_id, "name": name, "he": name_he, "type": "Restaurant",
                "address": clean(record.get("address")), "lat": lat, "lon": lon, "source": url,
            }
            imported_venues[venue_id] = row
            known[venue_id] = row
            for value in (name, name_he):
                if norm(value):
                    by_name[norm(value)].append(row)

    for item in items:
        store_id = clean(item.get("storeId") if provider == "10bis" else item.get("venueId"))
        venue_id = id_map.get(store_id)
        if not venue_id:
            issues["menu_without_verified_venue"] += 1
            continue
        currency = clean(item.get("currency") or "ILS")
        if currency != "ILS":
            issues["currency_mismatch"] += 1
            continue
        price = selected_price(item)
        if price is None:
            issues["unverified_price"] += 1
            continue
        name = clean(item.get("nameEnglish") or item.get("name"))
        if not name or re.search("[\u0590-\u05ff]", name):
            issues["untranslated_dish"] += 1
            continue
        day = clean(item.get("scrapedAt"))[:10]
        try:
            if date.fromisoformat(day) < date(2025, 7, 1) or date.fromisoformat(day) > date.today():
                raise ValueError()
        except ValueError:
            issues["invalid_observation_date"] += 1
            continue
        # An OSM-matched venue has an OSM listing URL, not a 10bis menu URL.
        source = valid_source(item.get("url") or item.get("sourceUrl"), provider) or source_by_store.get(store_id, "")
        if not source:
            issues["missing_menu_source"] += 1
            continue
        product_id = clean(item.get("productId") if provider == "10bis" else item.get("id"))
        if not product_id:
            product_id = norm(name + ":" + clean(item.get("categoryName") or item.get("category")))
        key = f"{provider}:{store_id}:{product_id}"
        category = menu_category(name, item.get("categoryNameEnglish") or item.get("categoryName") or item.get("category") or "")
        row = {
            "externalKey": key, "venueId": venue_id, "source": source, "name": name,
            "category": category, "variant": "", "price": price, "channel": "Delivery menu",
            "checked": day, "note": provider + " delivery price; verify at source",
        }
        hebrew = clean(item.get("nameHebrew"))
        if hebrew:
            row["searchAliases"] = [hebrew]
        old = imported_offers.get(key)
        if old is None or day >= old.get("checked", ""):
            imported_offers[key] = row

    new_venues = sorted(imported_venues.values(), key=lambda v: v["id"])
    new_offers = sorted(imported_offers.values(), key=lambda o: o["externalKey"])
    all_priced = {o["venueId"] for o in new_offers}
    report = {
        "provider": provider, "submitted_venue_rows": len(venues), "submitted_item_rows": len(items),
        "matched_or_verified_venues": len(id_map), "new_external_venues": len(new_venues),
        "total_external_menu_items": len(new_offers), "venues_with_raw_prices": len(all_priced),
        "rejections": dict(sorted(issues.items())), "ambiguous_matches": collision_list[:100],
        "warning": "Raw-priced venue count is not the count with qualifying representative mains. Municipality border and licensing require independent validation.",
    }
    return {"version": 1, "venues": new_venues, "offers": new_offers}, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("10bis", "wolt"), required=True)
    parser.add_argument("--venues", type=Path, required=True, help="10bis RESTAURANTS record or Wolt default venue dataset JSON")
    parser.add_argument("--items", type=Path, required=True, help="10bis dish dataset or Wolt menus dataset JSON")
    parser.add_argument("--geocodes", type=Path, help="Optional JSON map: 10bis storeId -> lat/lon or existing venueId")
    parser.add_argument("--catalog", type=Path, default=ROOT / "public/catalog.json")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--apply", action="store_true", help="Write cumulative, builder-readable import")
    parser.add_argument("--rights-confirmed", action="store_true", help="Confirm permission for public reuse, not just extraction")
    args = parser.parse_args(argv)
    if args.apply and not args.rights_confirmed:
        parser.error("--apply requires --rights-confirmed before publishing third-party data")
    geo = json.loads(args.geocodes.read_text(encoding="utf-8")) if args.geocodes else {}
    current = json.loads(args.catalog.read_text(encoding="utf-8"))
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else None
    imported, report = normalise(args.provider, rows_from_json(args.venues), rows_from_json(args.items), current, geo, previous)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.apply:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        pending = args.output.with_suffix(".tmp")
        pending.write_text(json.dumps(imported, ensure_ascii=False), encoding="utf-8")
        pending.replace(args.output)
        print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
