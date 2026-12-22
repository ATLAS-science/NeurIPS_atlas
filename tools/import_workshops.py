"""Write the data of the workshops held together with a conference, one small atlas per workshop.

A workshop with its own organizers and its own programme committee is a meeting of its own, so it gets a
galaxy of its own in the joint atlas, and a page of its own. It has no repository of its own: it lives in a
folder of this repository, for example mlsb/ for MLSB, with its data in mlsb/data/ and its page in docs/mlsb/
(build: ATLAS_SUB=mlsb). Its editions say with which conference they were held (`host: neurips`).

The same tool works in two repositories:
- NeurIPS_atlas: the workshops held only together with NeurIPS;
- ML-Workshops_atlas: the workshops held with NeurIPS and also with other conferences (ICML, ICLR ...).

It reads these tables of data/sources/ (TAB-separated; the first lines of every table explain it):
- workshop-series.tsv    the workshops: id, short name, full name, what it is about;
- workshop-items.tsv     what was given at every workshop: papers, talks, panels, organizers, with the people;
- hosts.tsv              days and places of the conferences.

Run:  python3 tools/import_workshops.py --repo NeurIPS_atlas
It writes, for every workshop, <id>/data/atlas.yaml, workshops.yaml, programs/<id><year>.txt and the dblp ids of
its people at the end of <id>/data/people.yaml. After it, build every workshop: tools/build_workshops.sh
"""
import argparse
import collections
import html
import pathlib
import re

import yaml

from atlas_lib import name_key, title_key

REPO = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO / "data" / "sources"
MARK = "# dblp ids, written by tools/import_workshops.py (do not edit by hand below this line)"
CONTACT = "ZGFuaWxhLmdvcm9kZWNreUBnbWFpbC5jb20="
READ = "2026-12-22"
SUFFIX = re.compile(r"\s+\d{4}$")          # dblp homonym number: "Wei Zhang 0015"
FRONT = re.compile(r"^(foreword|preface|front ?matter|message from|editorial|organizing committee|program committee|"
                   r"welcome|(an )?introduction to the \d|workshop on [\w\s]+$)", re.I)
PEOPLE_HEAD = """# Our own checked decisions about people. Read by tools/build_atlas.py.
# Almost every person here is a dblp person (tools/import_workshops.py writes the dblp id of every
# author), so write here only what dblp gets wrong.
#
# same:      these ids are ONE person
# different: these ids are DIFFERENT people
# info:      extra facts for one person

same: []
different: []
info:
"""


def table(name, columns):
    path = SRC / name
    if not path.exists():
        return []
    rows = [ln.split("\t") for ln in path.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("# ")]
    return [(r + [""] * columns)[:columns] for r in rows]


def code(pid):
    """a dblp person id in letters: "67/2499-3" -> "Dblpghxcejjyd" """
    letters = {"/": "x", "-": "y", **{str(i): "abcdefghij"[i] for i in range(10)}}
    return "Dblp" + "".join(c if c.isalpha() else letters.get(c, "y") for c in pid.lower())


def clean_title(t):
    t = re.sub(r"<[^>]+>", "", html.unescape(t)).strip().replace("|", "/")
    t = re.sub(r"\s+", " ", t)
    if t.endswith(".") and not t.endswith(".."):
        t = t[:-1]
    return "\u200b" + t if t[:1] in ("@", "#") else t     # a title may not start like a command or a comment


def text(s):
    return yaml.safe_dump(s, default_style='"', width=10 ** 6, allow_unicode=True).strip()


def spans(years):
    """2013, 2014, 2015, 2019 -> "2013-2015, 2019" """
    out = []
    for y in sorted(years):
        if out and out[-1][1] == y - 1:
            out[-1][1] = y
        else:
            out.append([y, y])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def write_people(sub, pid_of):
    path = sub / "people.yaml"
    head = path.read_text(encoding="utf-8").split(MARK)[0].rstrip() + "\n" if path.exists() else PEOPLE_HEAD
    body = [f'  - {{id: {k}, dblp: "{pid_of[k]}"}}' for k in sorted(pid_of)]
    path.write_text(head + MARK + "\n" + "\n".join(body) + "\n", encoding="utf-8")


def write_programme(path, label, year, host, items, who):
    """the papers first, then the talks and panels, then the organizers"""
    lines, left, seen = collections.defaultdict(list), [], set()
    for kind, title, authors, _, _ in items:
        title, people = clean_title(title), who(authors)
        if FRONT.search(title) and kind == "paper" or not people:
            left.append(f"# front matter or no authors, left out: {title}")
        elif kind == "paper" and title_key(title) in seen:
            left.append(f"# listed twice, kept once: {title}")
        elif kind == "organizer":
            lines[kind].append(f"@talk {title} | {'; '.join(p + ' [organizer]' for p in people)}")
        else:
            if kind == "paper":
                seen.add(title_key(title))
            lines[kind].append(f"{'' if kind == 'paper' else '@' + kind + ' '}{title} | {'; '.join(people)}")
    if not lines:
        return 0
    head = [f"# {label} {year}, held with {host} {year}"]
    for link in sorted({i[4] for i in items if "neurips.cc" in i[4]}):
        head.append(f"# source: {link} (read {READ})")
    if any(i[3] for i in items):
        head.append(f"# source: https://dblp.org/ (the book of the workshop; dblp XML dump https://dblp.org/xml/, read {READ})")
    if year < 2020 and not any(i[3] for i in items):
        head.append("# GAP: the page of the workshop names only the titles of the talks and papers, without the people. Here are the"
                    " organizers and the papers whose title is in dblp.")
    elif not lines["paper"]:
        head.append("# GAP: the page of the workshop names no papers.")
    body = lines["paper"]
    if lines["invited"] or lines["talk"] or lines["panel"]:
        body = body + ["@session Talks and panels |"] + lines["invited"] + lines["talk"] + lines["panel"]
    if lines["organizer"]:
        body = body + ["@session Organizers |"] + lines["organizer"]
    path.write_text("\n".join(head + left + body) + "\n", encoding="utf-8")
    return len(lines["paper"])


def write_meta(sub, wid, short, name, about, eds, repo, hosts):
    label = short.split(" (")[0]
    held = collections.defaultdict(set)
    for e in eds:
        held[e["host"]].add(e["year"])
    plain = name.split(" (")[0]
    held_text = " and ".join(f"{hosts[h][0]}, the {hosts[h][1]} ({spans(y)})" for h, y in held.items())
    common = repo == "ML-Workshops_atlas"
    gaps = "Not complete yet: the workshops before 2020 (their pages name the organizers, but not the people of the talks)"
    if common:
        gaps += ", and the workshops held with other conferences than " + " and ".join(hosts[h][0] for h in held)
    where = f"the folder {wid}/ of {'the atlas of machine learning workshops' if common else 'the NeurIPS atlas'}"
    (sub / "atlas.yaml").write_text(
        f"# Settings of the {label} atlas. It has no repository of its own: it lives in\n"
        f"# {where}, and its page is docs/{wid}/\n"
        f"# (build: ATLAS_SUB={wid}). Made by tools/import_workshops.py.\n"
        f"id: {wid}\n"
        f"short: {text(short)}\n"
        f"name: {text(name)}\n"
        "edition_word: workshop\n"
        f"repo: https://github.com/ATLAS-science/{repo}\n"
        f"site: https://atlas-science.github.io/{repo}/{wid}/\n"
        "intro: >-\n"
        f"  Every circle is a person who took part in {label}{'' if name_key(label) == name_key(name) else f' ({plain})'}.\n"
        f"  It is about {about}.\n"
        f"  It was held together with {held_text}, and has its own organizers and programme committee.\n"
        "  A line joins two people who wrote a paper together; a thicker line means more joint papers.\n"
        "  The papers, talks and organizers come from the pages of the workshop on the site of the conference and from\n"
        "  dblp, the computer science bibliography, which gives every author an id of their own.\n"
        "# e-mail for suggestions and corrections, coded (base64) so that robots do not collect it;\n"
        "# the page shows it only when the button \"Suggestions & corrections\" is pressed\n"
        f"contact_code: {CONTACT}\n"
        f"gaps: >-\n  {gaps}.\n"
        "talks_note: >-\n"
        "  Talks, panels and organizers are shown with a label and counted apart from the papers; choose what to\n"
        "  see in the list “Show”.\n", encoding="utf-8")
    lines = [f"# All {label} workshops known here, each held together with a conference, at the same place.",
             "#",
             "# n        entry number here (1, 2, 3...), not the workshop's own number",
             "# year     year it took place",
             "# dates    the days of the conference it was held with",
             "# place    the place of that conference",
             "# web      the page of the workshop on the site of the conference",
             "# program  the file in data/programs/ with its papers",
             "# checked  true when the days and the place were read on the record of the conference",
             "# host     the conference it was held together with: in the joint atlas the galaxy of the workshop",
             "#          touches the galaxies of its hosts",
             ""]
    for n, e in enumerate(eds, 1):
        lines.append(f'- {{n: {n}, year: {e["year"]}, dates: {text(e["dates"])}, place: {text(e["place"])}, '
                     f'web: "{e["web"]}", program: "{e["program"]}", checked: true, host: {e["host"]}}}')
    (sub / "workshops.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_list(index):
    rows = "\n".join(f'<tr><td><a href="{w}/">{html.escape(s)}</a></td><td>{html.escape(n)}</td><td>{y}</td><td>{k}</td></tr>'
                     for s, n, w, y, k in index)
    (REPO / "docs" / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Who wrote with whom at the workshops held with several machine learning conferences.">
<title>Machine Learning Workshops: Authors Atlases</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font: 16px/1.5 system-ui, sans-serif; max-width: 960px; margin: 0 auto; padding: 24px 16px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; vertical-align: top; padding: 6px 10px 6px 0; border-bottom: 1px solid #8884; }}
td:first-child {{ font-weight: 600; }}
</style>
</head>
<body>
<h1>Machine Learning Workshops: Authors Atlases</h1>
<p>These {len(index)} workshops were held together with several machine learning conferences (NeurIPS, ICML, ICLR and others).
Each has its own organizers and programme committee, so each has a map of its own: every circle is a person, and a line
joins two people who wrote a paper together. Click a workshop to open its map.</p>
<p>Here now: the workshops held with NeurIPS (2006-2026). All conferences on one map:
<a href="https://zebozebo702.github.io/Atlas_Science/">Atlas of Science Conferences</a>.</p>
<table>
<thead><tr><th>Workshop</th><th>Full name</th><th>Years</th><th>Papers</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</body>
</html>
""", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="name of this repository in ATLAS-science")
    ap.add_argument("--page", default=str(REPO / "docs" / "index.html"), help="the page of any atlas, for new workshops")
    args = ap.parse_args()
    hosts, when = {}, {}
    for conf, short, name, year, dates, place in table("hosts.tsv", 6):
        hosts[conf] = (short, name)
        when[conf, int(year)] = (dates, place)
    held = collections.defaultdict(lambda: collections.defaultdict(list))
    for conf, year, wid, *item in table("workshop-items.tsv", 8):
        held[wid][int(year), conf].append(item)          # kind, title, authors, dblp key, link
    index, total = [], 0
    for wid, short, name, about in table("workshop-series.tsv", 4):
        sub = REPO / wid / "data"
        (sub / "programs").mkdir(parents=True, exist_ok=True)
        for old in (sub / "programs").glob("*.txt"):
            old.unlink()
        spell = collections.defaultdict(collections.Counter)
        for fs in held[wid].values():
            for f in fs:
                for a in f[2].split(";"):
                    n, _, pid = a.rpartition("#")
                    if pid:
                        spell[pid][SUFFIX.sub("", n).strip()] += 1
        main_name = {p: min(c, key=lambda n: (-c[n], n)) for p, c in spell.items()}
        pid_of = {}

        def who(authors):
            out = []
            for a in authors.split(";"):
                n, _, pid = a.rpartition("#")
                shown = SUFFIX.sub("", n).strip()
                if pid:
                    full = f"{main_name[pid]} {code(pid)}"
                    pid_of[name_key(full)] = pid
                    shown = f"{shown} {{{full}}}"
                if shown and shown not in out:
                    out.append(shown)
            return out

        eds, papers = [], 0
        for (year, conf), items in sorted(held[wid].items()):
            prog = f"{wid}{year}{'' if sum(1 for y, _ in held[wid] if y == year) == 1 else conf}.txt"
            papers += write_programme(sub / "programs" / prog, short.split(" (")[0], year, hosts[conf][0], items, who)
            web = next((i[4] for i in items if "neurips.cc" in i[4]), items[0][4])
            eds.append({"year": year, "host": conf, "dates": when[conf, year][0], "place": when[conf, year][1],
                        "web": web, "program": prog})
        total += papers
        page = REPO / "docs" / wid / "index.html"
        if not page.exists():                  # the page is the same for every atlas
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(pathlib.Path(args.page).read_text(encoding="utf-8"), encoding="utf-8")
        write_meta(sub, wid, short, name, about, eds, args.repo, hosts)
        write_people(sub, pid_of)
        index.append((short, name, wid, spans({e["year"] for e in eds}), papers))
    rows = [f"| [{s}](https://atlas-science.github.io/{args.repo}/{w}/) | {n} | {y} | {k} |" for s, n, w, y, k in
            sorted(index, key=lambda r: r[0].lower())]
    (REPO / "WORKSHOPS.md").write_text(
        "# The workshops\n\nEvery workshop has a folder here with its data and a page of its own. "
        "Made by tools/import_workshops.py.\n\n| Workshop | Full name | Years | Papers |\n|---|---|---|---|\n"
        + "\n".join(rows) + "\n", encoding="utf-8")
    if not (REPO / "data" / "atlas.yaml").exists():      # a repository of workshops only: its start page is the list
        write_list(sorted(index, key=lambda r: r[0].lower()))
    print(f"{len(index)} workshops, {total} papers")


if __name__ == "__main__":
    main()
