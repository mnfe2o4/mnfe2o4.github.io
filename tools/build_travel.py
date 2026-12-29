"""Render static travel pages and exactly the data each map consumes."""
from collections import defaultdict
from datetime import date
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.common import ROOT, TEMPLATES, read_json, script
from markupsafe import Markup

MODES = {
    "flight": "航班", "train": "铁路", "bus": "巴士", "car": "自驾",
    "taxi": "打车", "charter": "包车", "coach": "团体巴士", "walk": "步行",
    "activity": "停留", "ferry": "轮渡", "boat": "游船", "cablecar": "缆车",
    "transit": "公共交通", "bike": "骑行", "unknown": "",
}


def image(photo, large=False, eager=False, extra=""):
    width, height = photo["width"], photo["height"]
    sw, lw = [round(width * min(1, limit / max(width, height))) for limit in (640, 2000)]
    return Markup(
        '<img src="{}" srcset="{} {}w, {} {}w" sizes="{}" width="{}" height="{}" '
        'alt="{}" loading="{}" decoding="async"{}>'
    ).format(photo["large" if large else "small"], photo["small"], sw, photo["large"], lw,
             extra or "(max-width: 700px) 100vw, (max-width: 1000px) 50vw, 400px",
             width, height, photo["caption"], "eager" if eager else "lazy",
             Markup(' fetchpriority="high"') if eager else "")


def clocks(leg):
    def clock(start, end, arrival):
        offset = (date.fromisoformat(arrival) - date.fromisoformat(leg["date"])).days if arrival else 0
        if end and offset:
            end += f" {offset:+d}"
        if start and end:
            return start + " → " + end
        if start:
            return start + " 出发"
        return end + " 抵达" if end else ""

    recorded = clock(leg.get("departureTime"), leg.get("arrivalTime"), leg.get("arrivalDate"))
    planned = clock(leg.get("scheduledDepartureTime"), leg.get("scheduledArrivalTime"),
                    leg.get("scheduledArrivalDate"))
    if recorded:
        yield ("实际 " if planned else "") + recorded
        if leg.get("timeLabel"):
            yield leg["timeLabel"]
    if planned:
        yield "计划 " + planned


def legend(trip):
    modes = {r["mode"] for r in trip["routes"]}
    labels = dict(trip.get("legends", []))
    for key in ["ferry", "flight", "train", "bus"]:
        if key in modes:
            labels.setdefault(key, "铁路 / 轨道交通" if key == "train" else MODES[key])
    if modes & {"taxi", "charter", "coach"}:
        labels["taxi"] = "打车 / 包车 / 团体巴士"
    return labels.items()


def pick(record, keys):
    return {key: record[key] for key in keys.split() if key in record}


def interactive(trip):
    # Keep static essays, tickets, station sources and other journeys out of this script.
    out = pick(trip, "id mapFocus mapLongitudeOrigin offlineRegion")
    fields = {
        "stops": "id name note coordinates",
        "days": "date stops title summary",
        "routes": "label day status mode coordinates geometryKind inferred mapNote",
        "photos": "id caption date time stop mapCoordinates mapLocationType locationLabel small large",
    }
    for group, names in fields.items():
        out[group] = [pick(item, names) for item in trip[group]]
    return out


def render_travel(site, data, picks):
    manifest = read_json(ROOT / "travel/js/manifest.json")
    trips = sorted(data["trips"], key=lambda t: t["dateStart"], reverse=True)
    covers = {t["id"]: next(p for p in t["photos"] if p["key"] == t["coverPhoto"]) for t in trips}
    common = dict(site=site, image=image)
    overview_scripts = [file for file in manifest if file not in ("js/gallery.js", "js/trip-map.js")]
    detail_scripts = [file for file in manifest if file != "js/overview.js"]
    settings = dict(map=data["map"], hasRouteSources=bool(data.get("routeSources")))

    def page_data(items):
        return script("TRAVEL_DATA", dict(settings, trips=items))

    home = TEMPLATES.get_template("travel/home.html")
    details = TEMPLATES.get_template("travel/detail.html")
    years = min(t["dateStart"][:4] for t in trips) + "–" + max(t["dateEnd"][2:4] for t in trips)
    overview = [pick(t, "id title country dateLabel overviewCoordinates") for t in data["trips"]]
    points = {t["id"]: t["overviewCoordinates"][0] for t in trips}
    latitude = " — ".join(f"{abs(points[p['id']]):.0f}° " + ("N" if points[p["id"]] >= 0 else "S")
                          for p in picks[:2])
    outputs = {
        "travel/data/pages/index.js": page_data(overview),
        "travel/index.html": home.render(
            **common, scripts=overview_scripts, page="index", title="旅行手记", description="用地图、照片与游记，记录沿途的风景。",
            trips=trips, covers=covers, picks=picks, latitude=latitude, years=years,
            count=sum(len(t["photos"]) for t in trips),
            countries=dict.fromkeys(t["country"] for t in data["trips"]),
            archive=sorted(data.get("archive", []), key=lambda x: x["startDateCandidate"], reverse=True)),
        "travel/map-sources.html": TEMPLATES.get_template("travel/sources.html").render(
            site=site, scripts=[], page="map-sources", title="地图与线路资料",
            description="地图和交通线路的公开资料来源。", sources=data["routeSources"],
            notices=data["routeDataNotices"]),
    }
    for i, t in enumerate(trips):
        key = t["id"]
        by_day = defaultdict(list)
        for photo in t["photos"]:
            by_day[photo["date"]].append(photo)
        essays = []
        for essay in t.get("essays", []):
            paragraphs = re.split(r"\n\s*\n", essay["body"].replace("\u200b", "").strip())
            essays.append((essay.get("title", ""), [p.strip().splitlines() for p in paragraphs if p.strip()]))
        outputs[f"travel/{key}.html"] = details.render(
            **common, scripts=detail_scripts, page=key, title=t["title"] + "旅行手记", description=t["intro"],
            t=t, cover=covers[key], places={s["id"]: s for s in t["stops"]}, by_day=by_day,
            essays=essays, following=trips[(i + 1) % len(trips)], clocks=clocks,
            modes=MODES, legends=legend(t), has_flights=any(l["mode"] == "flight" for l in t["transfers"]))
        outputs[f"travel/data/pages/{key}.js"] = page_data([interactive(t)])
    return outputs


if __name__ == "__main__":
    # Home page features and journey pages share the same configuration.
    from tools.build import main
    main()
