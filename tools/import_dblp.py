"""Write the programme files of the NeurIPS atlas from dblp.

NeurIPS is the Conference on Neural Information Processing Systems. It has been held every year since 1987, so
NeurIPS 2026 is the 40th. Until 2017 its short name was NIPS.

The papers are not copied by hand: they come from dblp, which lists every paper with its authors and
gives every author a *dblp person id* ("pid"). Two people with the same name have different pids
(dblp prints them "Wei Zhang 0015", "Wei Zhang 0001"), so the pid tells people apart better than the name.

Input files (made once; the first one is not kept in this repository):
  --dblp   one line per dblp record (https://dblp.org/xml/), TAB-separated: year, dblp key, dblp type, title,
           authors, pages, link, crossref (the dblp key of the book). Authors are "Name#pid" joined by ";".
           Records of conf/nips/ (https://dblp.org/db/conf/nips/).
  data/sources/extra-nips.tsv   the same columns: works that dblp lacks, found by comparing every year with the
           official archive https://proceedings.neurips.cc/ and with the programme on https://neurips.cc/. The last
           column names the book: conf/nips/<year>, or conf/nips/<year>#<name of the track in tracks.tsv>.
           An author is joined to a dblp person when dblp lists the same paper (for example its arXiv version), or
           when only one dblp person has this name, or only one of them wrote with a co-author of the paper;
           otherwise the pid is empty and the name is shown as printed.
  data/sources/tracks.tsv       dblp key, short id of the track: which papers of 2022-2025 belong to the track
           "Datasets and Benchmarks" or "Position Papers" (from https://proceedings.neurips.cc/).

The year of a paper is the year of the conference (dblp gives the year of printing: the book of 1987 came out in 1988).
Which books are NeurIPS itself: conf/nips/<year> (1996: conf/nips/1996N), conf/nips/2021db (Datasets and Benchmarks
2021), and the books of the competitions and demonstrations of 2019-2022 (conf/nips/<year>demo, conf/nips/2022cellseg).
All other books conf/nips/<year><name> hold workshops held with NeurIPS, which are atlases of their own;
conf/nips/1996 is a book of tutorials ("Tricks of the Trade"), not the proceedings.

Run:  python3 tools/import_dblp.py --dblp dblp-nips-all.tsv
It writes data/programs/neurips<year>.txt and the dblp ids of all people at the end of data/people.yaml.

How a person is written in a programme file: "Wei Zhang {Wei Zhang Dblpgcxccffyfb}".
The page shows the name as dblp prints it, without the number ("Wei Zhang").
The part in braces is the person's id: the name plus the dblp pid written in letters
(digits 0-9 -> a-j, "/" -> x, "-" -> y). So every dblp person is exactly one circle.
"""
import argparse
import collections
import html
import pathlib
import re

from atlas_lib import DATA, PROGRAMS, config, name_key, title_key

MARK = "# dblp ids, written by tools/import_dblp.py (do not edit by hand below this line)"
CONF = config()["id"]
SUFFIX = re.compile(r"\s+\d{4}$")          # dblp homonym number: "Wei Zhang 0015"
BOOK = re.compile(r"^conf/nips/(?:(1996)N|(\d{4})(db|demo|cellseg)?)(?:#(\w+))?$")
FRONT = re.compile(r"^(foreword|preface|front ?matter|message from|author index|subject index)\b", re.I)
SRC = DATA / "sources"
READ = "2026-12-22"
# the parts of a conference: id, kind (see CONFERENCE-ATLAS.md), name shown with every work
TRACKS = [("db", "paper", "Datasets and Benchmarks Track"),
          ("position", "paper", "Position Paper Track"),
          ("creative", "paper", "Creative AI Track"),
          ("competition", "paper", "Competition and Demonstration Track"),
          ("journal", "journal", "Journal-to-Conference Track")]


def code(pid):
    """a dblp person id in letters: "67/2499-3" -> "Dblpghxcejjyd" """
    table = {"/": "x", "-": "y", **{str(i): "abcdefghij"[i] for i in range(10)}}
    return "Dblp" + "".join(c if c.isalpha() else table.get(c, "y") for c in pid.lower())


def clean_title(t):
    t = re.sub(r"<[^>]+>", "", html.unescape(t)).strip().replace("|", "/")
    t = re.sub(r"\s+", " ", t)
    if t.endswith(".") and not t.endswith(".."):
        t = t[:-1]
    if t[:1] in ("@", "#"):
        t = "\u200b" + t     # a title may not start like a command or a comment
    return t


def book(f):
    """(year of the conference, id of the track or "") of a record, None when it is not NeurIPS itself"""
    m = BOOK.match(f[7])
    if not m or f[2] == "proceedings" or f[7] == "conf/nips/1996":
        return None
    part = {"db": "db", "demo": "competition", "cellseg": "competition"}.get(m.group(3), "")
    return int(m.group(1) or m.group(2)), m.group(4) or part


def first_page(f):
    m = re.match(r"\d+", f[5])
    return int(m.group()) if m else 10 ** 6


def read_tsv(path):
    return [(ln.split("\t") + [""] * 8)[:8] for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("# ")]


def tracks():
    lines = (SRC / "tracks.tsv").read_text(encoding="utf-8").splitlines()
    return dict(ln.split("\t") for ln in lines if ln and not ln.startswith("# "))


class People:
    """Writes the authors of a record as "Name {Main Name Dblp...}" and remembers their dblp ids."""

    def __init__(self, lines):
        spell = collections.defaultdict(collections.Counter)
        for f in lines:
            for a in html.unescape(f[4]).split(";"):
                name, _, pid = a.rpartition("#")
                if pid:
                    spell[pid][SUFFIX.sub("", name).strip()] += 1
        self.main = {pid: min(c, key=lambda n: (-c[n], n)) for pid, c in spell.items()}
        self.pid_of = {}

    def write(self, authors):
        out = []
        for a in html.unescape(authors).split(";"):
            name, _, pid = a.rpartition("#")
            shown = SUFFIX.sub("", name).strip()
            if pid:
                full = f"{self.main[pid]} {code(pid)}"
                self.pid_of[name_key(full)] = pid
                shown = f"{shown} {{{full}}}"
            if shown and shown not in out:
                out.append(shown)
        return out


def write_ids(path, pid_of, mark=MARK):
    """the dblp id of every person, after the decisions made by hand"""
    head = path.read_text(encoding="utf-8").split(mark)[0].rstrip() if path.exists() else ""
    if not re.search(r"(?m)^info:", head):
        head += "\n\ninfo:"
    body = [f'  - {{id: {k}, dblp: "{pid_of[k]}"}}' for k in sorted(pid_of)]
    path.write_text(head.lstrip() + "\n" + mark + "\n" + "\n".join(body) + "\n", encoding="utf-8")
    print(f"{path}: {len(body)} dblp ids")


def records(dblp):
    """all records of NeurIPS itself; a record of the extra file replaces the one of dblp with the same key"""
    extra = read_tsv(SRC / "extra-nips.tsv")
    keys = {f[1] for f in extra}
    return [f for f in read_tsv(dblp) if f[1] not in keys and book(f)] + [f for f in extra if book(f)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dblp", required=True)
    args = ap.parse_args()
    lines = records(args.dblp)
    track = tracks()
    who = People(lines)
    by_year = collections.defaultdict(list)
    for f in lines:
        by_year[book(f)[0]].append(f)
    for year, recs in sorted(by_year.items()):
        extra = [f for f in recs if not f[1].startswith("conf/")]
        head = [f"# {'NeurIPS' if year >= 2018 else 'NIPS'} {year}"]
        if len(extra) < len(recs):
            head.append(f"# source: https://dblp.org/db/conf/nips/ (dblp XML dump https://dblp.org/xml/, read {READ})")
        if extra:
            head.append(f"# source: https://proceedings.neurips.cc/ and https://neurips.cc/ (read {READ}):"
                        f" {len(extra)} works that dblp lacks (data/sources/extra-nips.tsv)")
        parts, left, seen = collections.defaultdict(list), [], set()
        for f in sorted(recs, key=lambda f: (bool(book(f)[1]), first_page(f), f[1])):
            title = clean_title(f[3])
            people = who.write(f[4])
            if FRONT.search(title) or not people:
                left.append(f"# {'front matter' if FRONT.search(title) else 'no authors in any source'}, left out: {title}")
                continue
            if title_key(title) in seen:
                left.append(f"# listed twice, kept once: {title}")
                continue
            seen.add(title_key(title))
            parts[book(f)[1] or track.get(f[1], "")].append(f"{title} | {'; '.join(people)}")
        body = list(parts.pop("", []))
        for tid, kind, name in TRACKS:
            if parts.get(tid):
                body += [f"@track {kind} {name}"] + parts.pop(tid) + ["@track"]
        if parts:
            raise SystemExit(f"{year}: unknown track {sorted(parts)}")
        head.append("# GAP: no sessions or session chairs (the proceedings list the papers only).")
        (PROGRAMS / f"{CONF}{year}.txt").write_text("\n".join(head + left + body) + "\n", encoding="utf-8")
        print(f"{CONF}{year}.txt: {len(seen)} works, {len(left)} left out")
    write_ids(DATA / "people.yaml", who.pid_of)


if __name__ == "__main__":
    main()
