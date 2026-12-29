"""Build public pages, detect stale output, or package a clean GitHub Pages site."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import shutil
import sys
import unicodedata

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.common import ROOT, TEMPLATES, featured, read_json, script
from tools.build_articles import SOURCES, load_articles
from tools.build_travel import render_travel
from tools.check_site import check_links, check_webp
from tools.check_travel_data import require, validate
from tools.travel_data import load_travel


class SearchText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def render_site(articles, site, picks):
    contents = {}
    outputs = {}
    highlights = site["highlights"]
    ranking = {slug: i for i, slug in enumerate(highlights)}
    require(ranking.keys() <= {a["slug"] for a in articles}, "Unknown featured article")
    articles = sorted(articles, key=lambda item: ranking.get(item["slug"], len(ranking)))
    base = TEMPLATES.get_template("base.html")
    for item in articles:
        slug = item["slug"]
        outputs[f"articles/{slug}.html"] = base.render(
            site=site, prefix="../", page="article", title=item["title"],
            description=item["meta_description"], eyebrow=item["eyebrow"],
            intro=item["intro"], math=item["math"], body=item["body"])
        text = SearchText()
        text.feed(item["body"])
        parts = [item[k] for k in ("title", "category", "card_title", "description", "intro")]
        if slug in highlights:
            card = highlights[slug]
            parts += [card[key] for key in ("title", "method", "finding", "next")]
        parts += item["tags"] + text.parts
        contents[slug] = unicodedata.normalize("NFKC", " ".join(" ".join(parts).split())).lower()
        # Existing public .md URLs are maintained as generated copies, never as inputs.
        if slug in site["markdownMirrors"]:
            outputs[f"articles/{slug}.md"] = (SOURCES / f"{slug}.md").read_text("utf-8-sig")
    outputs["assets/js/search-index.js"] = script("ARTICLE_SEARCH", contents)
    metadata = {
        "home": ("数学建模与数据分析", "Research and Experiments",
                 "我用 Monte Carlo 实验分析采样误差，也用数学模型比较游戏卡牌。可以直接试跑一次估计，或从算例查看推导。"),
        "about": ("关于我", "About This Site", "把正在学习的内容整理成可回看、可扩展的个人知识库。"),
        "404": ("糟糕！走错地方了", "404 Error", "这个链接可能写错了，或者内容还没有发布。先回首页继续看看别的内容吧。"),
    }
    for key, (title, eyebrow, intro) in metadata.items():
        name = "index" if key == "home" else key
        outputs[f"{name}.html"] = TEMPLATES.get_template(f"{key}.html").render(
            site=site, page=key, title=title, eyebrow=eyebrow, intro=intro, math=False,
            description=intro, prefix="/" if key == "404" else "", articles=articles,
            categories=dict.fromkeys(item["category"] for item in articles), picks=picks)
    return outputs


def asset_files(images):
    files = {".nojekyll", "article-math.js", "style.css", "assets/js/search.js", "assets/js/experiment.js",
             "assets/css/articles.css", "travel/travel.js", "travel/travel.css",
             "travel/vendor/leaflet/LICENSE", "travel/vendor/leaflet/leaflet.css",
             "travel/vendor/leaflet/leaflet.js", "travel/data/licenses/SFMTA_Transit_Data_License_Agreement.txt"}
    for pattern in ("articles/images/**/*.png", "articles/images/**/*.webp",
                    "travel/vendor/leaflet/images/*.png", "travel/js/*.js",
                    "travel/css/*.css", "travel/data/offline-*.js"):
        files.update(path.relative_to(ROOT).as_posix() for path in ROOT.glob(pattern))
    files.add("travel/data/offline-world.js")
    files.update("travel/" + name for name in images)
    for name in files:
        path = ROOT / name
        require(path.is_file() and path.resolve().is_relative_to(ROOT), f"Missing asset {name}")
    return files


def compile_site():
    data = load_travel()
    images = validate(data)
    site = read_json(ROOT / "config/site.json")
    picks = featured(site, data)
    articles = load_articles()
    outputs = render_site(articles, site, picks)
    outputs.update(render_travel(site, data, picks))
    static = asset_files(images)
    pages, links = check_links(outputs, static)
    print(f"{len(articles)} articles, {len(data['trips'])} trips, {len(images)//2} photos, "
          f"{data['flightCount']} flights; checked {pages} pages, {links} local references.")
    return outputs, static


def stale_files(outputs):
    stale = []
    for name, text in outputs.items():
        path = ROOT / name
        if not path.exists() or path.read_text("utf-8") != text:
            stale.append(name)
    for pattern in ("travel/*.html", "travel/data/pages/*.js", "articles/*.html", "articles/*.md"):
        for path in ROOT.glob(pattern):
            name = path.relative_to(ROOT).as_posix()
            if name not in outputs:
                stale.append("unexpected " + name)
    return stale


def write_outputs(directory, outputs):
    for name, text in outputs.items():
        path = directory / name
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists() or path.read_text("utf8") != text:
            path.write_text(text, encoding="utf8", newline="\n")


def package(outputs, static):
    dest = ROOT / "dist"
    require(dest.resolve() == dest, "dist must be a project-local directory")
    expected = set(outputs) | static
    for path in dest.rglob("*"):
        require(not path.is_symlink() and path.resolve().is_relative_to(dest), f"Unsafe output: {path}")
        if path.is_file():
            require(path.relative_to(dest).as_posix() in expected, f"Unexpected file in dist: {path}")
    write_outputs(dest, outputs)
    for name in sorted(static):
        src, target = ROOT / name, dest / name
        target.parent.mkdir(exist_ok=True, parents=True)
        if not target.is_file() or src.read_bytes() != target.read_bytes():
            shutil.copyfile(src, target)
    print(f"Packaged {len(expected)} public files in dist/")


def check_site(check=True, dist=False):
    outputs, static = compile_site()
    if check or dist:
        for name in static:
            if name.startswith("travel/images/"):
                check_webp(ROOT / name)
    if check:
        stale = stale_files(outputs)
        require(not stale, "Stale generated files. Run python tools/build.py and review:\n" + "\n".join(stale))
        print("Generated pages, data, search index and image metadata passed.")
    else:
        write_outputs(ROOT, outputs)
    if dist:
        package(outputs, static)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated files without overwriting the checkout")
    parser.add_argument("--dist", action="store_true", help="also create the release package")
    args = parser.parse_args()
    check_site(args.check, args.dist)


if __name__ == "__main__":
    main()
