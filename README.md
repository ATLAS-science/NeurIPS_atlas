# NeurIPS (NIPS) Authors Atlas

**Open the atlas: https://atlas-science.github.io/NeurIPS_atlas/**

A map of the people of **NeurIPS, the Conference on Neural Information Processing Systems** (called NIPS until 2017):
one of the largest yearly meetings on machine learning, that is, on how a computer can learn from examples (thousands of
photos of cats and dogs) instead of following rules written by hand.

- Every circle is a person who took part in NeurIPS.
- A line joins two people who wrote a paper together. A thicker line means more joint papers.
- People linked by a chain of co-authors (a co-author of a co-author, and so on) form a *group*.
  The colours show the largest groups.

Click a circle to see the person's NeurIPS papers and co-authors.
Type a name or a word of a title in the search box.

## What is inside

Every NeurIPS from the first one in 1987 to 2026. The exact numbers of the current build are in
[`data/stats.json`](data/stats.json).

- **Papers**: the papers of the proceedings, with the *Datasets and Benchmarks* and *Position Papers* tracks (the person
  card names the track).
- **Demos, journal papers, competitions, Creative AI**: shown with a label and counted apart from the papers.
- **Programmes**: sessions, session chairs, invited talks, tutorials and panels, where a programme was found (see below).
- **Workshops**: 205 workshops that were held only together with NeurIPS are atlases of their own, because they have
  their own organizers and programme committees. Each has a folder here with its data and a page of its own: see the list in
  [WORKSHOPS.md](WORKSHOPS.md). Their papers are not counted as NeurIPS papers. Workshops that were also held with other
  conferences are in [ML-Workshops_atlas](https://github.com/ATLAS-science/ML-Workshops_atlas) and
  [CV-Workshops_atlas](https://github.com/ATLAS-science/CV-Workshops_atlas).

## Where the data come from

- [dblp](https://dblp.org/db/conf/nips/), the computer science bibliography (dump of 2026-12-21, licence CC0).
  dblp gives every author an id of their own, so two people with the same name stay two circles.
- [proceedings.neurips.cc](https://proceedings.neurips.cc/), the open archive of the conference: every year was compared
  with it on 2026-12-22, and the papers dblp lacks were added (`data/sources/extra-nips.tsv`).
- [neurips.cc](https://neurips.cc/), the site of the conference: the works of 2026, which are not in dblp yet, the
  programmes of 2006-2026 and the pages of the workshops.
- The old programmes of 1988-2002: the announcements sent to the mailing list
  [Connectionists](https://mailman.srv.cs.cmu.edu/mailman/listinfo/connectionists) and the
  [old pages of the conference](https://www.cs.cmu.edu/Groups/NIPS/). Each programme file names its source.

## What is missing

- The programmes of 1987, 1991, 1994, 2000 and 2003-2005; the sessions of 1995, 1996 and 2002; the sessions and invited
  talks of 1999.
- The session chairs of most years: the programmes on the site do not name them.
- The people of the workshop talks and papers before 2020 (the pages name only the titles and the organizers), and the
  workshops before 2006.
- Some author names of the works that dblp lacks fit no single person in dblp and are written as printed.

Do you know something that is missing or wrong? Press "Suggestions & corrections" on the page, or open an
[issue](https://github.com/ATLAS-science/NeurIPS_atlas/issues).

## Files

| File | What it is |
|---|---|
| `docs/` | the web page; `docs/parts/`: its data in small parts, loaded when you come closer or choose a person (`tools/atlas_parts.py`) |
| `data/programs/neurips<year>.txt` | the papers and the programme of one conference, one line each ([format](data/programs/README.md)) |
| `data/workshops.yaml` | the list of conferences: number, dates, place |
| `data/sources/extra-nips.tsv`, `tracks.tsv` | the works dblp lacks; the track of a paper |
| `data/sources/workshop-*.tsv`, `hosts.tsv` | the workshops and what was given there |
| `<workshop>/data/`, `docs/<workshop>/` | the data and the page of one workshop |
| `tools/import_dblp.py` | writes the programme files |
| `data/programme/`, `tools/add_programme.py` | the programmes, and the tool that adds them to the programme files |
| `tools/import_workshops.py`, `tools/build_workshops.sh` | write and build the workshops |
| `tools/build_atlas.py`, `tools/check_atlas.py` | build and check the atlas (the same in all [conference atlases](CONFERENCE-ATLAS.md)) |

To rebuild: `pip install -r requirements.txt`, then `python3 tools/check_atlas.py && python3 tools/build_atlas.py`.
