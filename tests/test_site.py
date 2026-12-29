import json
from pathlib import Path
import tempfile
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler

from tools.build import compile_site
from tools.build_travel import clocks
from tools.check_site import check_links, check_webp
from tools.check_travel_data import point, validate
from tools.preview_site import ROOT, SiteHandler
from tools.travel_data import load_travel


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs, cls.static = compile_site()
        cls.data = load_travel()
        cls.trips = {t["id"]: t for t in cls.data["trips"]}

    def test_release_and_overview(self):
        paths = set(self.outputs) | self.static
        self.assertFalse(any(name.startswith(("content/", "tools/", "templates/", ".git", "tests/"))
                             for name in paths))
        self.assertNotIn("travel/data/trips.js", paths)
        home = self.outputs["index.html"]
        self.assertLess(home.index('id="works"'), home.index('id="travel-heading"'))
        self.assertLess(home.index('id="current"'), home.index('id="travel-heading"'))
        for key in ["index", *self.trips]:
            html = self.outputs[f"travel/{key}.html"]
            self.assertNotIn('src="data/offline-', html)
            self.assertNotIn('src="vendor/leaflet/leaflet.js"', html)
            text = self.outputs[f"travel/data/pages/{key}.js"]
            payload = json.loads(text.removeprefix("window.TRAVEL_DATA = ").removesuffix(";\n"))
            if key == "index":
                self.assertEqual({r["id"] for r in payload["trips"]}, set(self.trips))
                self.assertTrue(all("routes" not in r and "photos" not in r for r in payload["trips"]))
            else:
                self.assertEqual([t["id"] for t in payload["trips"]], [key])
                self.assertNotIn("essays", payload["trips"][0])

    def test_duplicate_flights_and_dates(self):
        flights = [leg for t in self.trips.values() for leg in t["transfers"] if leg["mode"] == "flight"]
        shared = [l for l in flights if l["id"] == "2025-12-17-lh411"]
        self.assertEqual(len(shared), 2)
        self.assertEqual(self.data["flightCount"], len({l["id"] for l in flights}))
        self.assertIn("+1", next(clocks(shared[0])))
        bad = dict(self.data, scopeEnd="2023-01-01")
        with self.assertRaisesRegex(ValueError, "published range"):
            validate(bad)

    def test_route_regressions(self):
        seattle = self.trips["seattle"]
        day = next(x for x in seattle["days"] if x["date"] == "2025-11-23")
        self.assertIn("Metro K 线", day["transport"])
        self.assertNotIn("J Line", day["transport"])
        self.assertIn("in-n-out-lax", day["stops"])
        self.assertIn("G7027", self.outputs["travel/wuxi-sakura-2024.html"])
        self.assertEqual(self.trips["qiandao-lake-2025"]["transfers"][-1]["to"], "shanghai-south")
        self.assertIn("rinku-town", self.trips["kyoto-autumn-2024"]["days"][-1]["stops"])
        self.assertTrue(all(t["days"] == sorted(t["days"], key=lambda d: d["date"])
                            for t in self.trips.values()))
        self.assertFalse(point([True, 3]))
        self.assertFalse(point([42, float("nan")]))

    def test_story_and_map_agree(self):
        nanao = self.trips["chaoshan-2025"]
        light = next(p for p in nanao["photos"] if p["key"] == "e1a6841c110d")
        self.assertEqual(light["stop"], "changshanwei")
        self.assertNotIn("C5565", self.outputs["travel/chongqing-chengdu-2023.html"])
        kyoto = self.trips["kyoto-autumn-2024"]
        dinner = next(p for p in kyoto["photos"] if p["key"] == "20241129-kyoto-0243")
        self.assertEqual(dinner["stop"], "hankyu-kawaramachi")
        self.assertEqual(dinner["mapLocationType"], "place")
        for trip in self.trips.values():
            stops = {s["id"]: s["coordinates"] for s in trip["stops"]}
            for photo in trip["photos"]:
                if photo.get("mapLocationType") == "place" and photo.get("mapCoordinates"):
                    self.assertEqual(photo["mapCoordinates"], [round(n, 3) for n in stops[photo["stop"]]],
                                     photo["id"])
        trip = self.trips["ontario-2025"]
        day = dict(trip["days"][0], stops=["riverside-transit", "mills"])
        with self.assertRaisesRegex(ValueError, "daily stop order"):
            validate(dict(self.data, trips=[dict(trip, days=[day])]))

    def test_photo_and_link_errors(self):
        trip = self.trips["seattle"]
        photo = dict(trip["photos"][0], stop="in-n-out-lax")
        corrupted = dict(trip, photos=[photo] + trip["photos"][1:])
        with self.assertRaisesRegex(ValueError, "not visited"):
            validate(dict(self.data, trips=[corrupted]))
        with self.assertRaisesRegex(ValueError, "missing published target"):
            check_links({"index.html": "", "404.html": '<a href="index.html">home</a>'}, set())
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "private.webp"
            photo.write_bytes(b"RIFF\x0c\x00\x00\x00WEBPEXIF\x00\x00\x00\x00")
            with self.assertRaisesRegex(ValueError, "Metadata"):
                check_webp(photo)

    def test_deep_404(self):
        http = ThreadingHTTPServer(("127.0.0.1", 0), partial(SiteHandler, directory=str(ROOT)))
        server = Thread(target=http.serve_forever, daemon=True)
        server.start()
        try:
            with self.assertRaises(HTTPError) as error:
                build_opener(ProxyHandler({})).open(
                    f"http://127.0.0.1:{http.server_port}/articles/nested/missing.html", timeout=5)
            self.assertEqual(error.exception.code, 404)
            html = error.exception.read().decode("utf-8")
            self.assertIn('href="/style.css"', html)
            self.assertIn('href="/index.html"', html)
        finally:
            http.shutdown()
            http.server_close()
            server.join()
