"""Build the public catalog from reviewed menu rows and optional OSM XML tiles."""
import csv
from datetime import date
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from food_categories import refine_category

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "breakfast": "https://www.cafe-dizengoff.com/_files/ugd/6eee6a_5806a99fe5d141a3924ad6b6caac2e2e.pdf",
    "lunch": "https://www.cafe-dizengoff.com/_files/ugd/6eee6a_cbeb088e5f01458980a79b2202cad9cb.pdf",
    "summer": "https://www.goocha.co.il/wp-content/uploads/2026/06/גוצה-אוכל-אנגלית-קיץ-26-קטן.pdf",
}
CHECKED = "2026-12-06"
MIN_MENU_DATE = date(2025, 7, 1)
# Approximate street centerlines with a small allowance for facing storefronts.
AREA = [(34.761,32.074),(34.765,32.0737),(34.7687,32.0724),
        (34.7711,32.0679),(34.7731,32.063),(34.7816,32.0704),
        (34.7820,32.0738),(34.78156,32.081),(34.7818,32.085),
        (34.7825,32.0879),(34.7725,32.0901),(34.769,32.0905),(34.762,32.089)]
AMENITIES = dict(restaurant="Restaurant", cafe="Café", fast_food="Takeaway",
                 food_court="Food court", ice_cream="Ice cream", bar="Bar", pub="Pub")
REPLACED_OSM_PLACES = {"osm-node-2078978143"}  # Tzina’s former premises now house Spice House.
SHOPS = dict(bakery="Bakery", pastry="Pastry shop", deli="Deli", coffee="Coffee shop",
             confectionery="Sweets", ice_cream="Ice cream")


def inside(lon, lat):
    crossings = 0
    for (x1, y1), (x2, y2) in zip(AREA, AREA[1:] + AREA[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2-x1)*(lat-y1)/(y2-y1)+x1:
            crossings += 1
    return crossings % 2 == 1


def rows(name):
    with (ROOT / "data" / name).open(encoding="utf8", newline="") as file:
        return list(csv.reader(file, delimiter="\t"))


def osm_venues():
    venues = {}
    tiles = sorted((ROOT / "work/osm").glob("*.xml"))
    if not tiles:
        # Preserve the last checked-in OSM snapshot when working on an
        # environment without the original source tiles. Never replace a
        # city-wide catalog with an empty pilot merely by rebuilding.
        previous = ROOT / "public/catalog.json"
        if previous.exists():
            saved = json.loads(previous.read_text(encoding="utf-8"))
            return [venue for venue in saved.get("venues", [])
                    if venue.get("id", "").startswith("osm-")]
    for path in tiles:
        tile = ET.parse(path).getroot()
        nodes = {node.get("id"): (float(node.get("lon")), float(node.get("lat")))
                 for node in tile.findall("node")}
        for feature in tile:
            tags = {tag.get("k"): tag.get("v") for tag in feature.findall("tag")}
            kind = AMENITIES.get(tags.get("amenity")) or SHOPS.get(tags.get("shop"))
            name = tags.get("name:en") or tags.get("name")
            if not kind or not name or feature.tag not in {"node", "way"}:
                continue
            identifier = feature.get("id")
            points = [nodes[identifier]] if feature.tag == "node" else [
                nodes[ref.get("ref")] for ref in feature.findall("nd") if ref.get("ref") in nodes]
            if not points:
                continue
            lon, lat = (sum(axis) / len(points) for axis in zip(*points))
            if not inside(lon, lat):
                continue
            address = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street:en") or tags.get("addr:street"))))
            key = f"osm-{feature.tag}-{identifier}"
            if key in REPLACED_OSM_PLACES:
                continue
            venues[key] = dict(id=key, name=name, he=tags.get("name:he") or tags.get("name"),
                               type=kind, lat=lat, lon=lon, address=address,
                               source=f"https://www.openstreetmap.org/{feature.tag}/{identifier}")
    return list(venues.values())


def canonical(value):
    return re.sub(r"[\W_]+", "", value.casefold())


manual = [dict(id=id_, name=name, he=he, type=kind, address=address, lat=float(lat),
               lon=float(lon), source=source)
          for id_, name, he, kind, address, lat, lon, source in rows("branches.tsv")]
venues = manual[:]
for venue in osm_venues():
    if any(
        (canonical(venue["name"]) == canonical(existing["name"])
         or venue.get("he") and existing.get("he") and canonical(venue["he"]) == canonical(existing["he"]))
        and math.hypot(venue["lat"] - existing["lat"], venue["lon"] - existing["lon"]) < 0.0005
        for existing in venues
    ):
        continue
    venues.append(venue)

offers = []
for venue_id, source, name, category, aliases, variants, *note in rows("menus.tsv"):
    if not any(venue["id"] == venue_id for venue in manual):
        raise ValueError(f"Unknown branch {venue_id}")
    for entry in variants.split(";"):
        variant, raw_price = entry.split("=")
        price = float(raw_price)
        if not math.isfinite(price) or price <= 0:
            raise ValueError(f"Invalid price for {name}")
        offers.append(dict(venueId=venue_id, source=SOURCES[source], name=name, category=category,
                           aliases=aliases, variant=variant, price=price, channel="Dine-in menu",
                           checked=CHECKED, note=note[0] if note else ""))

# Directory snapshots carry their original price date and sales channel.
venue_by_id = {venue["id"]: venue for venue in venues}
for venue_id, name, kind, address, lat, lon, source in rows("online-branches.tsv"):
    venue = venue_by_id.get(venue_id)
    if venue is None:
        if not kind:
            raise ValueError(f"Missing OSM branch {venue_id}. Check the source tiles.")
        venue = dict(id=venue_id, name=name, type=kind, address=address,
                     lat=float(lat), lon=float(lon), source=source)
        venues.append(venue)
        venue_by_id[venue_id] = venue
    else:
        venue.update(name=name, address=address)
        if kind and lat and lon:
            venue.update(type=kind, lat=float(lat), lon=float(lon), source=source)

for venue_id, source, name, category, aliases, variant, raw_price, channel, observed, note in rows("online-menus.tsv"):
    if venue_id not in venue_by_id:
        raise ValueError(f"Unknown online-menu branch {venue_id}")
    observed_on = date.fromisoformat(observed)
    if observed_on < MIN_MENU_DATE:
        raise ValueError(f"Published price evidence predates the menu cutoff for {name}")
    price = float(raw_price)
    if not math.isfinite(price) or price <= 0:
        raise ValueError(f"Invalid online price for {name}")
    offers.append(dict(venueId=venue_id, source=source, name=name, category=category,
                       aliases=aliases, variant=variant, price=price, channel=channel,
                       checked=observed_on.isoformat(), note=note))

# Optional, reviewed third-party feed. The importer preserves stable source IDs and
# requires explicit approval for public reuse. Keep this separate from raw data.
external_path = ROOT / "data/external-menu-catalog.json"
if external_path.exists():
    external = json.loads(external_path.read_text(encoding="utf-8"))
    if external.get("version") != 1:
        raise ValueError("Unsupported external menu catalog schema")
    for venue in external["venues"]:
        if venue["id"] in venue_by_id:
            raise ValueError(f"External venue ID conflicts with primary catalog: {venue['id']}")
        if not venue.get("source") or not venue.get("name"):
            raise ValueError(f"Invalid imported venue: {venue.get('id')}")
        if not math.isfinite(float(venue["lat"])) or not math.isfinite(float(venue["lon"])):
            raise ValueError(f"Invalid imported coordinates: {venue.get('id')}")
        venues.append(venue)
        venue_by_id[venue["id"]] = venue
    seen_keys = set()
    for offer in external["offers"]:
        key = offer.get("externalKey")
        if not key or key in seen_keys:
            raise ValueError(f"Duplicate or missing external menu identity: {key}")
        seen_keys.add(key)
        if offer["venueId"] not in venue_by_id:
            raise ValueError(f"Orphan imported offer: {key}")
        when = date.fromisoformat(offer["checked"])
        if when < MIN_MENU_DATE:
            raise ValueError(f"Imported price too old: {key}")
        amount = float(offer["price"])
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError(f"Invalid imported price: {key}")
        if offer.get("channel") != "Delivery menu" or not offer.get("source"):
            raise ValueError(f"Unlabelled imported price source: {key}")
        offers.append(offer)

labels = json.loads((ROOT / "data/english-labels.json").read_text(encoding="utf-8"))
hebrew = re.compile(r"[\u0590-\u05ff]")

for records, fields in ((venues, ("name", "address")), (offers, ("name", "category", "variant", "note"))):
    for record in records:
        for field in fields:
            original = record.get(field, "")
            if not hebrew.search(original):
                continue
            english = labels.get(original)
            if not english or hebrew.search(english):
                raise ValueError(f"Missing English label for {field}: {original}")
            record.setdefault("searchAliases", []).append(original)
            record[field] = english

for offer in offers:
    offer["category"] = refine_category(offer["name"], offer["category"])

output = ROOT / "public/catalog.json"
pending = output.with_suffix(".tmp")
pending.write_text(json.dumps({"venues": venues, "offers": offers}, ensure_ascii=False), encoding="utf-8")
pending.replace(output)
print(f"{len(venues)} venues, {len(offers)} menu prices")
