"""Write a very big atlas in parts, so that a phone does not load 85,000 people to see the map.

It works like an online map: from far away the page shows a ready picture, with the names of the most active
people (like the names of big cities), closer a dot for everybody, and only close up it loads the people of the
place you look at.

docs/atlas.js            the index: the conferences, the numbers of the start card, the most active people
                         (`stars`), and where the parts are and which piece of the map each covers (`tiles`)
docs/parts/far.webp      the far picture: the biggest group of co-authors (dots and lines, white on transparent;
                         the page gives it its colour); rest.webp: everybody else
docs/parts/dots.js       the place of every person, 5 bytes each: sharp dots at every zoom, and a click on a dot
                         tells which pack to load
docs/parts/people/<n>.js PACK people who are near each other on the map, with all their papers and everybody on them
docs/parts/names.js      every name, titles.js: every title, both for the search box, loaded at the first search
docs/parts/all.js        everybody and everything, loaded only when a choice needs it (years, "first authors only"...)

Every person and paper keeps its number of the whole atlas, so the page can put any parts together.
Used by tools/build_atlas.py for an atlas of more than MANY people. Needs pillow for the pictures.
"""
import base64
import collections
import hashlib
import json
import math
import struct

from atlas_lib import WORK_KINDS

MANY = 25000        # an atlas with more people than this is written in parts
PACK = 300          # people per pack
STARS = 400         # the most active people, whose names are written on the map before anybody is loaded
OTHER_WORK = tuple(k for k in WORK_KINDS if k not in ("paper", "poster"))      # industry, demo, journal
USUAL = ("al", "dblp", "orcid", "aff", "c", "why", "h")     # fields where most people have the same value
SLIM = ("al", "why", "dblp", "orcid", "aff", "c")           # not needed to draw a co-author who is not chosen


def js(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def by_place(ids, P):
    """The people in an order where every PACK in a row fill one rectangle of the map: the map is cut in two halves
    across its longer side, each half again, and so on (each cut falls between two packs)."""
    if len(ids) <= PACK:
        return sorted(ids)
    xs, ys = [P[i]["x"] for i in ids], [P[i]["y"] for i in ids]
    a, b = ("x", "y") if max(xs) - min(xs) >= max(ys) - min(ys) else ("y", "x")
    ids = sorted(ids, key=lambda i: (P[i][a], P[i][b], i))
    cut = PACK * (math.ceil(len(ids) / PACK) // 2)
    return by_place(ids[:cut], P) + by_place(ids[cut:], P)


def is_work(q):
    return q["k"] in WORK_KINDS


def count_people(P, PP, edges):
    """What the page counts for a person over the whole atlas, so it is right before everything is loaded:
    papers, posters, talks (not chairs), works as first author, works, items, first year, co-authors and, only for
    a person who has some, industry papers, demonstrations, journal papers."""
    deg = collections.Counter(x for a, b, _w in edges for x in (a, b))
    out = []
    for i, q in enumerate(P):
        its = [PP[k] for k in q["p"]]
        kinds = collections.Counter(x["k"] for x in its)
        works = [x for x in its if is_work(x)]
        out.append([kinds["paper"], kinds["poster"], len(its) - len(works) - kinds["session"],
                    sum(1 for x in works if x["a"][0] == i), len(works), len(its),
                    min((x["y"] for x in its), default=0), deg[i]])
        other = [kinds[k] for k in OTHER_WORK]
        if any(other):
            out[-1] += other
    return out


def start_numbers(atlas, totals, pack_of):
    """The numbers of the start card for the first view (all years, every kind): the same counting as overview()."""
    P, kinds = atlas["people"], collections.Counter(q["k"] for q in atlas["papers"])
    sessions, works = kinds["session"], sum(kinds[k] for k in WORK_KINDS)

    def top(n):
        best = sorted((i for i in range(len(P)) if totals[i][n] > 0), key=lambda i: (-totals[i][n], P[i]["name"].lower()))
        return [[i, totals[i][n], P[i]["name"], pack_of[i]] for i in best[:12]]
    return {"authors": sum(1 for t in totals if t[4]), "papers": kinds["paper"], "posters": kinds["poster"],
            **{k: kinds[k] for k in OTHER_WORK}, "talks": sum(kinds.values()) - works - sessions, "panels": kinds["panel"],
            "sessions": sessions, "links": len(atlas["edges"]), "groups": len(atlas["groups"]),
            "largest": max(atlas["groups"], default=0), "people": len(P), "several": 0,
            "top_papers": top(0), "top_coauthors": top(7)}


def table(rows):
    """[[number, {field: value}], ...] -> the field names once, then only the values (None = no such field)."""
    count = collections.Counter(f for _, q in rows for f in q)
    fields = sorted(count, key=lambda f: (-count[f], f))
    out = []
    for i, q in rows:
        v = [q.get(f) for f in fields]
        while v and v[-1] is None:
            v.pop()
        out.append([i] + v)
    return fields, out


def part(name, ks, P, PP, totals, pack_of, own=None):
    """A part: the papers ks and everybody on them. own: a pack, where only its own people come with everything
    (the others are marked sl = slim). The papers of a person are left out: the page finds them itself."""
    who = sorted({a for k in ks for a in PP[k]["a"]} | {r[0] for k in ks for r in PP[k].get("r", [])})
    usual = {f: json.loads(collections.Counter(js(P[i][f]) for i in who).most_common(1)[0][0]) for f in USUAL}
    people = []
    for i in who:
        slim = own is not None and i not in own
        q = {f: v for f, v in P[i].items() if f != "p" and not (f in usual and v == usual[f]) and not (slim and f in SLIM)}
        q["id"] = q["id"][5:] if q["id"].startswith("name:") else ":" + q["id"]
        q.update(t=totals[i], pk=pack_of[i], **({"sl": 1} if slim else {}))
        people.append([i, q])
    papers = [[k, {f: v for f, v in PP[k].items() if v != "" and (f, v) != ("k", "paper")}] for k in ks]
    (pf, people), (kf, papers) = table(people), table(papers)
    return {"c": name, "df": usual, "pf": pf, "people": people, "kf": kf, "papers": papers, "edges": []}


def picture(path, members, links, P, box, size):
    """Dots of people and faint lines of joint papers. box: (x, y, r), the piece of the map. White; the page colours it."""
    from PIL import Image, ImageDraw            # pip install pillow
    x0, y0, r = box
    k = size / (2 * r)
    at = {i: ((P[i]["x"] - x0 + r) * k, (P[i]["y"] - y0 + r) * k) for i in members}
    im = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(im)
    for a, b, _w in links:
        if a in at and b in at:
            d.line([*at[a], *at[b]], fill=56)
    dot = max(1.0, 9 * k)
    for i in sorted(at, reverse=True):            # the most active last, so they lie on top
        n = len(P[i]["p"])
        s = dot * (1.8 if n > 20 else 1.3 if n > 5 else 1)
        x, y = at[i]
        d.ellipse([x - s, y - s, x + s, y + s], fill=255)
    Image.merge("LA", (Image.new("L", (size, size), 255), im)).save(path, "WEBP", quality=60, alpha_quality=50, method=6)
    return {"src": f"parts/{path.name}?v={version(path.read_bytes())}", "x": x0, "y": y0, "r": r}


def dots(order, P, box):
    """The place of every person, in the order of the packs (person n of this list is in pack n // PACK): all x,
    then all y (two bytes each, 0-65535 over the width of the map), then one byte: 3 * group + size."""
    x0, y0, r = box
    k = 65535 / (2 * r)
    n = len(order)
    kind = bytes(3 * (P[i]["g"] if 0 <= P[i]["g"] < 6 else 6) + (2 if len(P[i]["p"]) > 20 else 1 if len(P[i]["p"]) > 5 else 0)
                 for i in order)
    return base64.b64encode(struct.pack(f"<{n}H", *(round((P[i]["x"] - x0 + r) * k) for i in order))
                            + struct.pack(f"<{n}H", *(round((P[i]["y"] - y0 + r) * k) for i in order)) + kind).decode()


def version(body):
    return hashlib.md5(body).hexdigest()[:10]


def write_parts(docs, atlas):
    P = [dict(q, h=0) for q in atlas["people"]]
    PP, edges, meta = atlas["papers"], atlas["edges"], atlas["meta"]
    out = docs / "parts"
    (out / "people").mkdir(parents=True, exist_ok=True)
    for old in [*out.iterdir(), *(out / "people").iterdir()]:
        if old.suffix in (".js", ".webp"):
            old.unlink()

    def save(name, call, data):
        body = f"window.{call}({js(data)});\n".encode("utf-8")
        (out / name).write_bytes(body)
        return f"parts/{name}?v={version(body)}"

    totals = count_people(P, PP, edges)
    order = by_place(range(len(P)), P)
    pack_of = [0] * len(P)
    for n, i in enumerate(order):
        pack_of[i] = n // PACK
    packs, tiles = [], []
    for b in range(0, len(order), PACK):
        own = set(order[b:b + PACK])
        ks = sorted({k for i in own for k in P[i]["p"]})
        packs.append(save(f"people/{b // PACK}.js", "ATLAS_PART", part(f"p{b // PACK}", ks, P, PP, totals, pack_of, own)))
        xs, ys = [P[i]["x"] for i in own], [P[i]["y"] for i in own]
        tiles.append([math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))])

    xs, ys = [q["x"] for q in P], [q["y"] for q in P]
    cx, cy = round((min(xs) + max(xs)) / 2, 1), round((min(ys) + max(ys)) / 2, 1)
    r = math.ceil(max(math.hypot(x - cx, y - cy) for x, y in zip(xs, ys))) + 20
    main = [i for i, q in enumerate(P) if q["g"] == 0]
    whole = (cx, cy, r)
    layers = [dict(picture(out / "rest.webp", set(range(len(P))) - set(main), edges, P, whole, 1024), g=-1),
              dict(picture(out / "far.webp", main, edges, P, whole, 2048), g=0)]
    places = save("dots.js", "ATLAS_DOTS", dots(order, P, whole))
    everything = save("all.js", "ATLAS_PART", part(0, list(range(len(PP))), P, PP, totals, pack_of))
    names = save("names.js", "ATLAS_NAMES", {"rows": [
        [q["id"][5:] if q["id"].startswith("name:") else ":" + q["id"], q["name"], totals[i][5], pack_of[i], totals[i][4], q["al"] or 0]
        for i, q in enumerate(P)]})
    titles = save("titles.js", "ATLAS_TITLES", [[q["t"], q["y"], q["a"], q["k"]] for q in PP])
    index = {k: v for k, v in atlas.items() if k not in ("people", "papers", "edges")}
    index.update({
        "conferences": [{k: meta[k] for k in ("id", "short", "name", "edition_word", "repo", "site")}],
        "galaxies": [{"c": 0, "x": cx, "y": cy, "r": r, "n": len(P)}],
        "people": [], "papers": [], "edges": [],
        "split": {"np": len(P), "nk": len(PP), "years": [min(q["y"] for q in PP), max(q["y"] for q in PP)],
                  "parts": {"0": {"js": everything, "people": len(P), "works": sum(map(is_work, PP))}},
                  "names": names, "titles": titles, "packs": packs, "tiles": tiles, "pack": PACK, "layers": layers, "dots": places,
                  # number, name, place, items; the most active first (the people are sorted so)
                  "stars": [[i, P[i]["name"], P[i]["x"], P[i]["y"], totals[i][5], pack_of[i]] for i in range(min(STARS, len(P)))],
                  "summary": start_numbers(atlas, totals, pack_of)}})
    (docs / "atlas.js").write_text("window.ATLAS = " + js(index) + ";\n", encoding="utf-8")
