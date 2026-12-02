"""A page for reading the test set and every answer, without the automatic grades.

    python -m fasit.les        writes resultater/les.html and opens it

Grades are left out on purpose: whoever reads this may grade the answers by hand
afterwards, and knowing what the rules said would pull them towards it.
"""

import html
import json
import subprocess
import sys
from collections import defaultdict

from .build import load
from .prompts import KEYS, VARIANTS, render
from .run import MODELS, RESULTS

PAGE = RESULTS.parent / "les.html"
NAMES = {v.key: v.name for v in VARIANTS}
FAMILIES = {
    "håndbok": "Personalhåndbok",
    "faktura": "Faktura",
    "kilder": "Kilder",
    "fysio": "Fysioterapi",
}
KINDS = {"svar": "har svar", "mangler": "felle: står ikke der", "premiss": "felle: feil premiss"}

CSS = """
:root { color-scheme: light dark; --bg:#f7f7f5; --card:#fff; --ink:#1d1d1f; --muted:#6b6b70;
  --line:#e2e2de; --accent:#2f5bd3; --trap:#b4531a; }
@media (prefers-color-scheme: dark) { :root { --bg:#15161a; --card:#1e2026; --ink:#e8e8ea;
  --muted:#9a9aa3; --line:#2e3038; --accent:#8aa8ff; --trap:#f0a066; } }
* { box-sizing: border-box; }
body { margin:0; font:15px/1.5 -apple-system, system-ui, sans-serif; background:var(--bg); color:var(--ink); }
header { position:sticky; top:0; z-index:2; background:var(--bg); border-bottom:1px solid var(--line);
  padding:12px 24px; display:flex; gap:20px; align-items:baseline; flex-wrap:wrap; }
header h1 { font-size:18px; margin:0; }
header a { color:var(--accent); text-decoration:none; }
main { max-width:1100px; margin:0 auto; padding:16px 24px 80px; }
.intro { color:var(--muted); max-width:70ch; }
h2.family { margin:40px 0 8px; font-size:22px; }
.toc { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:12px; }
.toc a { font:13px ui-monospace, monospace; padding:2px 6px; border:1px solid var(--line);
  border-radius:4px; color:var(--ink); text-decoration:none; }
.toc a.trap { color:var(--trap); }
section.task { background:var(--card); border:1px solid var(--line); border-radius:8px;
  padding:16px 20px; margin:14px 0; scroll-margin-top:70px; }
.id { font:600 14px ui-monospace, monospace; }
.kind { font-size:13px; color:var(--muted); margin-left:8px; }
.kind.trap { color:var(--trap); }
.q { font-size:17px; font-weight:600; margin:6px 0 2px; }
.key { margin:0 0 10px; }
.key b { color:var(--muted); font-weight:500; }
details { border-top:1px solid var(--line); padding:6px 0; }
summary { cursor:pointer; color:var(--accent); }
summary .note { color:var(--muted); font-size:13px; margin-left:6px; }
pre { white-space:pre-wrap; word-wrap:break-word; font:13px/1.45 ui-monospace, monospace;
  background:var(--bg); border:1px solid var(--line); border-radius:6px; padding:10px 12px;
  max-height:420px; overflow:auto; margin:6px 0; }
.answers { display:grid; gap:10px; margin:6px 0 4px 14px; }
.model { font-size:13px; font-weight:600; margin-top:4px; }
.model span { font-weight:400; color:var(--muted); }
"""


def answers() -> dict[tuple[str, str], dict[str, str]]:
    """(task, variant) -> {model: answer}, round 1."""
    out = defaultdict(dict)
    for m in MODELS:
        path = RESULTS / (m.name.replace(":", "_") + ".jsonl")
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["round"] == 1 and not r.get("error"):
                out[(r["task_id"], r["variant"])][m.name] = r
    return out


def page() -> str:
    e = html.escape
    test_set = load()
    given = answers()
    parts = [
        "<!doctype html><html lang='no'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Fasit: oppgaver og svar</title><style>{CSS}</style></head><body>",
        "<header><h1>Fasit</h1>",
        *(f"<a href='#{f}'>{name}</a>" for f, name in FAMILIES.items()),
        "</header><main>",
        "<p class='intro'>Alle 120 oppgavene med fasit, dokumentet modellen fikk, og hva hver modell "
        "svarte i hver av de fem variantene (runde 1). Den automatiske rettingen er bevisst ikke "
        "med, så du kan rette blindt etterpå. Oransje ID-er er feller: svaret står ikke i "
        "dokumentet, eller spørsmålet bygger på noe som ikke stemmer.</p>",
    ]
    for family, name in FAMILIES.items():
        tasks = [t for t in test_set.tasks if t.family.value == family]
        parts.append(f"<h2 class='family' id='{family}'>{name}</h2><div class='toc'>")
        parts += [
            f"<a href='#{t.id}' class='{'trap' if t.refuse else ''}'>{t.id}</a>" for t in tasks
        ]
        parts.append("</div>")
        for t in tasks:
            doc = test_set.document(t)
            trap = "trap" if t.refuse else ""
            parts += [
                f"<section class='task' id='{t.id}'>",
                f"<span class='id'>{t.id}</span><span class='kind {trap}'>{KINDS[t.kind.value]}</span>",
                f"<p class='q'>{e(t.question)}</p>",
                f"<p class='key'><b>Fasit:</b> {e(t.answer)}</p>",
                f"<details><summary>Dokumentet<span class='note'>{e(t.document_id)}</span></summary>",
                f"<pre>{e(doc)}</pre></details>",
            ]
            for v in KEYS:
                got = given.get((t.id, v), {})
                parts.append(
                    f"<details><summary>Variant {v}: {e(NAMES[v])}"
                    f"<span class='note'>{len(got)} svar</span></summary><div class='answers'>"
                    f"<details><summary>Hele spørsmålet slik modellen fikk det</summary>"
                    f"<pre>{e(render(t, doc, v))}</pre></details>"
                )
                for m in MODELS:
                    if m.name in got:
                        r = got[m.name]
                        cut = ", avkuttet" if r.get("cut_off") else ""
                        parts.append(
                            f"<div><div class='model'>{e(m.name)} <span>{r['seconds']} s{cut}</span>"
                            f"</div><pre>{e(r['answer'].strip())}</pre></div>"
                        )
                parts.append("</div></details>")
            parts.append("</section>")
    parts.append("</main></body></html>")
    return "\n".join(parts)


def main() -> int:
    PAGE.write_text(page(), encoding="utf-8")
    print(f"Skrevet til {PAGE}")
    if sys.platform == "darwin":
        subprocess.run(["open", str(PAGE)], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
