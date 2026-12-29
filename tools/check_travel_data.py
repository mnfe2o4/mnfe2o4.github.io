"""Validate public records and their relationships before rendering."""
from datetime import date, time
import json
import math
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.common import ROOT
from tools.travel_data import load_travel


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(records, key, origin):
    ids = {row[key] for row in records}
    require(len(ids) == len(records), f"{origin}: duplicate {key}")
    return ids


def point(p):
    return (isinstance(p, list) and len(p) == 2
            and all(type(x) in (int, float) and math.isfinite(x) for x in p)
            and -90 <= p[0] <= 90 and -180 <= p[1] <= 180)


def validate(data):
    limit = date.fromisoformat(data["scopeEnd"])
    unique(data["trips"], "id", "trips")
    ids, flights, images = set(), set(), set()
    for t in data["trips"]:
        key = t["id"]
        first, last = (date.fromisoformat(t[k]) for k in ("dateStart", "dateEnd"))
        require(first <= last <= limit, f"{key}: dates outside published range")
        require(point(t["overviewCoordinates"]) and len(t["mapFocus"]) >= 2 and
                all(map(point, t["mapFocus"])), f"{key}: invalid focus")
        region = t.get("offlineRegion", "offline-map")
        require(re.fullmatch("offline-[a-z-]+", region) and
                (ROOT / f"travel/data/{region}.js").is_file(), f"{key}: missing basemap")
        stops = unique(t["stops"], "id", key)
        for stop in t["stops"]:
            require(stop["coordinates"] is None or point(stop["coordinates"]),
                    f"{key}: bad stop {stop['id']}")
        unique(t["days"], "date", key)
        days = {d["date"]: set(d["stops"]) for d in t["days"]}
        require(list(days) == sorted(days), f"{key}: days out of order")
        for when, visits in days.items():
            require(first <= date.fromisoformat(when) <= last and visits <= stops,
                    f"{key}: {when} unknown stop or invalid date")
        require(t["coverPhoto"] in unique(t["photos"], "key", key), f"{key}: bad cover")
        for p in t["photos"]:
            pid = p["id"]
            require(pid not in ids and p["date"] in days and p["stop"] in stops, f"Invalid photo {pid}")
            ids.add(pid)
            require(p["stop"] in days[p["date"]] or (p.get("inTransit") and p.get("locationLabel")),
                    f"{pid}: stop not visited on photo date")
            coords = p.get("mapCoordinates")
            if coords is not None:
                require(point(coords) and all(round(x, 3) == x for x in coords)
                        and p.get("mapLocationType") in {"area", "place"}, f"{pid}: invalid location type or excessive precision")
            require(p["width"] > 0 and p["height"] > 0 and p["caption"].strip(), f"{pid}: image info")
            if p.get("time"):
                time.fromisoformat(p["time"])
            for kind in ("small", "large"):
                path = p[kind]
                require(re.fullmatch(r"images/" + re.escape(key) + r"/[\w.-]+\.webp", path)
                        and path not in images and (ROOT / "travel" / path).is_file(),
                        f"{pid}: missing or duplicate {kind} image {path}")
                images.add(path)
        unique(t["routes"], "id", key)
        unique(t["transfers"], "id", key)
        leg_dates = [l["date"] for l in t["transfers"]]
        require(leg_dates == sorted(leg_dates), f"{key}: transfers out of order")
        for leg in t["transfers"]:
            require(leg["from"] in stops and leg["to"] in stops and leg["date"] in days,
                    f"{key}: invalid transfer {leg['id']}")
            for field in ("departureTime", "arrivalTime", "scheduledDepartureTime", "scheduledArrivalTime"):
                if leg.get(field):
                    time.fromisoformat(leg[field])
            if leg["mode"] == "flight":
                flights.add(leg["id"])
        # A day can return to the same station. Match any ordered pair of visits.
        ordered_stops = {d["date"]: d["stops"] for d in t["days"]}
        plotted = []
        for route in t["routes"]:
            rid = route["id"]
            require(route["day"] in days and len(route["coordinates"]) >= 2
                    and all(map(point, route["coordinates"])), f"{key}: bad route {rid}")
            for end in ("from", "to"):
                if route.get(end):
                    require(route[end] in stops, f"{rid}: unknown {end}")
            start, end = route.get("from"), route.get("to")
            visits = ordered_stops[route["day"]]
            if start and end and start != end and start in visits and end in visits:
                require(end in visits[visits.index(start) + 1:],
                        f"{key}: {rid} contradicts daily stop order")
            if route["mode"] == "flight":
                plotted.append(route["flightId"])
        require(sorted(plotted) == sorted(l["id"] for l in t["transfers"] if l["mode"] == "flight"),
                f"{key}: flight table and map disagree")
    require(len(flights) == data["flightCount"], "Flight count mismatch")
    raw = json.dumps(data, ensure_ascii=False)
    require(not re.search(r"[A-Za-z]:[\\/](?!/)|(?:/Users/|/home/)", raw), "Local path in public data")
    for name in ("sourcePath", "originalTimeRaw", "sourceScreenshot", "originalCoordinates",
                 "本人补充", "由本人确认", "待核实", "证据说明"):
        require(name not in raw, f"Private field or working note: {name}")
    return images


if __name__ == "__main__":
    from tools.build import check_site
    check_site()
