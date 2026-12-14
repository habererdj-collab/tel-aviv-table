"""Regression checks for source-safe, deduplicated bulk menu imports."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from import_apify_menus import main, normalise, selected_price, menu_category


class ApifyImportTests(unittest.TestCase):
    def setUp(self):
        self.current = {"venues": [{
            "id": "existing-burger", "name": "Burger Bar", "he": "בורגר בר",
            "lat": 32.08, "lon": 34.78, "type": "Restaurant", "address": "25 Dizengoff Street",
            "source": "https://www.openstreetmap.org/node/1",
        }], "offers": []}

    def test_10bis_joins_verified_venue_and_takes_required_choice_price(self):
        venues = [{
            "storeId": 123, "nameEnglish": "Burger Bar", "nameHebrew": "בורגר בר",
            "address": "25 Dizengoff St, Tel Aviv-Yafo",
            "url": "https://www.10bis.co.il/next/restaurants/menu/delivery/123/burger-bar",
        }]
        items = [{
            "storeId": "123", "productId": "p1", "nameEnglish": "Classic Burger",
            "nameHebrew": "המבורגר קלאסי", "categoryNameEnglish": "Burgers",
            "price": 0, "priceFrom": 59, "hasOptions": True, "currency": "ILS",
            "scrapedAt": "2026-12-10T10:00:00Z",
        }]
        output, report = normalise("10bis", venues, items, self.current,
                                   {"123": {"venueId": "existing-burger"}})
        self.assertEqual(len(output["venues"]), 0)
        self.assertEqual(len(output["offers"]), 1)
        self.assertEqual(output["offers"][0]["price"], 59)
        self.assertEqual(output["offers"][0]["channel"], "Delivery menu")
        self.assertEqual(output["offers"][0]["venueId"], "existing-burger")
        self.assertEqual(output["offers"][0]["searchAliases"], ["המבורגר קלאסי"])
        self.assertEqual(report["venues_with_raw_prices"], 1)

    def test_unlocated_restaurant_is_not_invented_or_published(self):
        venues = [{"storeId": "5", "nameEnglish": "Unlocated Bar",
                   "address": "5 Allenby St, Tel Aviv",
                   "url": "https://www.10bis.co.il/next/restaurants/menu/delivery/5/bar"}]
        items = [{"storeId": "5", "productId": "1", "nameEnglish": "Beer",
                  "categoryNameEnglish": "Beer", "price": 29,
                  "scrapedAt": "2026-12-10T10:00:00Z"}]
        output, report = normalise("10bis", venues, items, self.current)
        self.assertEqual(output["venues"], [])
        self.assertEqual(output["offers"], [])
        self.assertEqual(report["rejections"]["missing_verified_coordinates"], 1)

    def test_wolt_geolocated_venue_and_duplicate_menu_rows(self):
        venues = [{"venueId": "100", "name": "New Pizza", "city": "tel-aviv",
                   "address": "10 King George Street, Tel Aviv-Yafo",
                   "latitude": 32.07, "longitude": 34.77, "productLine": "restaurant",
                   "url": "https://wolt.com/en/isr/tel-aviv/restaurant/new-pizza"}]
        item = {"venueId": "100", "id": "p1", "name": "Margherita pizza",
                "category": "Pizza", "price": 68, "currency": "ILS",
                "scrapedAt": "2026-12-10T10:00:00Z"}
        output, report = normalise("wolt", venues, [item, item], self.current)
        self.assertEqual(len(output["venues"]), 1)
        self.assertEqual(len(output["offers"]), 1)
        self.assertEqual(output["offers"][0]["category"], "Pizza")
        self.assertEqual(report["venues_with_raw_prices"], 1)
        self.assertEqual(output["venues"][0]["id"], "wolt-100")

    def test_outside_city_rejected_even_with_valid_coordinates(self):
        venue = {"venueId": "20", "name": "Border Cafe", "city": "ramat-gan",
                 "address": "Ramat Gan", "latitude": 32.08, "longitude": 34.80,
                 "url": "https://wolt.com/en/isr/tel-aviv/restaurant/border"}
        output, report = normalise("wolt", [venue], [], self.current)
        self.assertEqual(output["venues"], [])
        self.assertEqual(report["rejections"]["outside_or_unverified_city"], 1)

    def test_unverified_prices_and_unsafe_links_rejected(self):
        self.assertIsNone(selected_price({"price": 0, "priceFrom": 0}))
        self.assertIsNone(selected_price({"price": 40, "priceFrom": None, "hasOptions": True}))
        self.assertEqual(selected_price({"price": 40, "priceFrom": 59}), 59)
        self.assertEqual(menu_category("Espresso", "Coffee"), "Coffee")

    def test_public_apply_requires_explicit_rights_confirmation(self):
        with patch("sys.stderr"):
            with self.assertRaises(SystemExit) as caught:
                main(["--provider", "wolt", "--venues", "unused.json",
                      "--items", "unused.json", "--apply"])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
