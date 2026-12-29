"""Read one curated journey at a time, then resolve links to shared segments."""
from datetime import date
import re

from tools.common import ROOT, read_json

SOURCE = ROOT / "content/travel"
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")


def date_label(leg):
    start = date.fromisoformat(leg["date"])
    end = date.fromisoformat(leg.get("arrivalDate") or leg["date"])
    return start.strftime("%m.%d") + (end.strftime("—%m.%d") if end != start else "")


def load_trip(directory, flights):
    t = read_json(directory / "trip.json")
    if directory.name != t["id"] or t["id"] in {"index", "map-sources"}:
        raise ValueError(f"{directory}: invalid or reserved trip id")
    t["photos"] = read_json(directory / "photos.json")
    t["routes"] = read_json(directory / "routes.json")
    t["transfers"] = read_json(directory / "transfers.json")
    for entry in t.get("essays", []):
        name = entry.pop("file")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+\.md", name):
            raise ValueError(f"Invalid essay filename in {directory}")
        entry["body"] = (directory / name).read_text(encoding="utf-8")

    stops = {s["id"]: s for s in t["stops"]}
    routes = {r["id"]: r for r in t["routes"]}
    for leg in t["transfers"]:
        if "flight" in leg:
            key = leg.pop("flight")
            leg.update(flights[key], id=key, mode="flight")
        if "routeRefs" in leg:
            parts = [routes[key] for key in leg.pop("routeRefs")]
            if any(r["day"] != leg["date"] for r in parts):
                raise ValueError(f"{leg['id']}: connection crosses day boundary")
            services = " → ".join(r["service"] for r in parts)
            leg["service"] = leg.get("service", "{services}").format(services=services)
        leg.setdefault("dateLabel", date_label(leg))
    transfers = {item["id"]: item for item in t["transfers"]}
    for route in t["routes"]:
        if "flight" in route:
            key = route.pop("flight")
            flight = transfers[key]
            a, b = flight["from"], flight["to"]
            route.update(day=flight["date"], mode="flight", flightId=key,
                         label=f"{flight['service']}：{stops[a]['name']} → {stops[b]['name']}")
            route["from"], route["to"] = a, b
            # Airport markers are the endpoints of a schematic connection.
            route["coordinates"][0] = stops[a]["coordinates"]
            route["coordinates"][-1] = stops[b]["coordinates"]
        elif "transfer" in route:
            leg = transfers[route.pop("transfer")]
            route.update(day=leg["date"], mode=leg["mode"], service=leg["service"])
            route["from"], route["to"] = leg["from"], leg["to"]
        if "service" in route:
            route["label"] = route.get("label", "{service}").format(service=route["service"])
    for day in t["days"]:
        services = {l["id"]: l["service"] for l in t["transfers"] if l["date"] == day["date"]}
        label = day.get("transport", "").format_map(services)
        if "航班" not in label and any(l["date"] == day["date"] and l["mode"] == "flight"
                                     for l in t["transfers"]):
            label = label + "、航班" if label else "航班"
        day["transport"] = label
    return t


def load_travel(source=SOURCE):
    data = read_json(source / "index.json")
    flights = read_json(source / "flights.json")
    order = data.pop("order")
    available = {path.parent.name for path in source.glob("*/trip.json")}
    if (len(order) != len(set(order)) or available != set(order)
            or not all(SLUG.fullmatch(x) for x in order)):
        raise ValueError("Travel index and trip folders do not match")
    data["trips"] = [load_trip(source / key, flights) for key in order]
    used = {l["id"] for t in data["trips"] for l in t["transfers"] if l["mode"] == "flight"}
    if used != flights.keys():
        raise ValueError(f"Flight registry mismatch: {used ^ flights.keys()}")
    data["flightCount"] = len(used)
    return data
