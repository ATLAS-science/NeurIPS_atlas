"""Check the data files of the atlas before every commit.

Run:  python3 tools/check_atlas.py
It stops with a clear message at the first kind of problem it finds:
- data/atlas.yaml: all settings are there;
- data/workshops.yaml: numbers 1, 2, 3... in order, years growing, every
  "program" file exists, every programme file is named in workshops.yaml;
- data/programs/*.txt: every line can be read (see data/programs/README.md),
  no paper without authors, no empty name, no name with a stray comma;
- data/people.yaml: every decision has ids, confidence and evidence.
"""
import re
import sys

from atlas_lib import CONFIDENCE, DATA, PROGRAMS, WORK_KINDS, config, load_yaml, name_key, parse_program, workshops

problems = []


def bad(msg):
    problems.append(msg)


def check_workshops():
    ws = workshops()
    if not ws:
        bad("data/workshops.yaml is empty")
    named = set()
    for k, w in enumerate(ws, start=1):
        for f in ("n", "year", "dates", "place", "web", "program", "checked"):
            if f not in w:
                bad(f"workshops.yaml: no. {w.get('n')} has no field '{f}'")
        if w.get("n") != k:
            bad(f"workshops.yaml: entry {k} has n={w.get('n')} (expected {k})")
        if k > 1 and w.get("year", 0) < ws[k - 2].get("year", 0):
            bad(f"workshops.yaml: year {w.get('year')} is before {ws[k - 2].get('year')}")
        # host: the conference the edition was held inside (e.g. ismvl), or two conferences held together
        # that share the event (e.g. "dsd seaa")
        if "host" in w and not re.fullmatch(r"[a-z][a-z0-9-]*( [a-z][a-z0-9-]*)?", str(w["host"] or "")):
            bad(f"workshops.yaml: {w.get('year')} has host '{w['host']}' (expected the short id of a conference atlas, e.g. ismvl, or two of them, e.g. 'dsd seaa')")
        if w.get("program"):
            named.add(w["program"])
            if not (PROGRAMS / w["program"]).exists():
                bad(f"workshops.yaml: {w['year']} names {w['program']}, which is not in data/programs/")
    for path in sorted(PROGRAMS.glob("*.txt")):
        if path.name not in named:
            bad(f"data/programs/{path.name} is not named in workshops.yaml")
    return named


def check_programs(named):
    for name in sorted(named):
        path = PROGRAMS / name
        try:
            items = parse_program(path)
        except ValueError as e:
            bad(str(e))
            continue
        if not any(it["kind"] in WORK_KINDS for it in items):
            # a year whose papers are lost may keep only its talks, if the file says so in a "# GAP:" line
            known_gap = "# GAP:" in path.read_text(encoding="utf-8")
            if not (known_gap and any(it["kind"] != "session" for it in items)):
                bad(f"{name}: no papers")
        head = path.read_text(encoding="utf-8").splitlines()[:3]
        if not any(line.startswith("# source:") for line in head):
            bad(f"{name}: the first lines must say '# source: <url> (fetched <date>)'")
        for it in items:
            where = f"{name}:{it['line']}"
            if not it["title"]:
                bad(f"{where}: empty title")
            if it["kind"] != "session" and not it["authors"]:
                bad(f"{where}: a {it['kind']} without people")
            for a in it["authors"]:
                n = a["name"]
                if "," in n or "|" in n:
                    bad(f"{where}: name '{n}' has a comma (write 'Given Surname', people separated by ';')")
                if name_key(n) == "name:":
                    bad(f"{where}: name '{n}' has no letters")


def check_people():
    d = load_yaml(DATA / "people.yaml", {})
    for kind in ("same", "different"):
        for k, x in enumerate(d.get(kind) or [], start=1):
            ids = x.get("ids") or []
            if len(ids) < 2:
                bad(f"people.yaml: {kind} no. {k} needs at least two ids")
            if any(not str(i).startswith("name:") for i in ids):
                bad(f"people.yaml: {kind} no. {k}: ids start with 'name:'")
            if x.get("confidence") not in CONFIDENCE:
                bad(f"people.yaml: {kind} no. {k}: confidence must be one of {CONFIDENCE}")
            if not x.get("evidence"):
                bad(f"people.yaml: {kind} no. {k}: write the evidence")
    for k, x in enumerate(d.get("info") or [], start=1):
        if not str(x.get("id", "")).startswith("name:"):
            bad(f"people.yaml: info no. {k} needs an id that starts with 'name:'")


if __name__ == "__main__":
    config()
    check_programs(check_workshops())
    check_people()
    if problems:
        print("\n".join(problems))
        sys.exit(f"{len(problems)} problem(s)")
    print("data OK")
