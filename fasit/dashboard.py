"""The results as one self-contained web page: docs/index.html.

    python -m fasit.dashboard        writes docs/index.html and opens it

No libraries and nothing loaded from the internet: the charts are SVG written here, and a few
lines of JavaScript show the exact numbers on hover or keyboard focus. Every number is also in
a table on the page, so nothing depends on hovering. `docs/` can be served as GitHub Pages.
"""

import html
import re
import subprocess
import sys
from pathlib import Path

from .analysis import (
    MODEL_NAMES,
    Analysis,
    Share,
    agreement,
    analyse,
    answer_text,
    by_family,
    lengths,
    paired,
    pooled,
    premise,
)
from .prompts import KEYS, VARIANTS

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"
NAMES = {v.key: v.name for v in VARIANTS}
FAMILIES = {
    "håndbok": "Personalhåndbok",
    "faktura": "Faktura",
    "kilder": "Kilder",
    "fysio": "Fysioterapi",
}
SHORT = {"qwen3:4b-q4_K_M": "qwen3:4b"}
e = html.escape

# Sequential blue (palette.md), lightest = closest to zero. Text on the four darkest is white.
RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def short(model: str) -> str:
    return SHORT.get(model, model)


def pct(x: float, decimals: int = 0) -> str:
    return f"{100 * x:.{decimals}f}".replace(".", ",") + " %"


def comma(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def ci(s: Share) -> str:
    lo, hi = s.interval
    return f"{100 * lo:.0f}–{100 * hi:.0f} %"


def tip(value: str, label: str) -> str:
    """Attributes that make a mark show `value` (strong) and `label` on hover and focus."""
    return f' class="mark" tabindex="0" data-v="{e(value)}" data-l="{e(label)}" aria-label="{e(value + ", " + label)}"'


# --- Charts ---------------------------------------------------------------------------------


def panel(model: str, invented: dict[str, Share], rejected: dict[str, Share]) -> str:
    """One small multiple: invented (of the traps) and rejected (of the answerable) across A-E."""
    w, h, left, right, top, bottom = 210, 220, 34, 12, 30, 34
    xs = {v: left + i * (w - left - right) / 4 for i, v in enumerate(KEYS)}

    def y(p):
        return top + (1 - p) * (h - top - bottom)

    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(short(model))}">']
    out.append(f'<text x="{left}" y="16" class="ptitle">{e(short(model))}</text>')
    for p in (0, 0.5, 1):
        out.append(
            f'<line x1="{left}" x2="{w - right}" y1="{y(p)}" y2="{y(p)}" class="{"axis" if p == 0 else "grid"}"/>'
        )
        out.append(
            f'<text x="{left - 6}" y="{y(p) + 4}" class="tick" text-anchor="end">{int(p * 100)}</text>'
        )
    for v in KEYS:
        out.append(f'<text x="{xs[v]}" y="{h - 14}" class="tick" text-anchor="middle">{v}</text>')
    for series, cls, what in (
        (rejected, "s2", "avviste et riktig svar"),
        (invented, "s1", "diktet"),
    ):
        pts = " ".join(f"{xs[v]:.1f},{y(series[v].p):.1f}" for v in KEYS)
        out.append(f'<polyline points="{pts}" class="line {cls}"/>')
        for v in KEYS:
            s = series[v]
            of = "av fellene" if series is invented else "av oppgavene med svar"
            label = f"{short(model)}, variant {v} ({NAMES[v]}): {what}, {s.k} av {s.n} {of}. 95 %: {ci(s)}"
            out.append(f'<g{tip(pct(s.p), label)}><circle cx="{xs[v]}" cy="{y(s.p)}" r="12" class="hit"/>'
                       f'<circle cx="{xs[v]}" cy="{y(s.p)}" r="4" class="dot {cls}"/></g>')  # fmt: skip
    a = invented["A"]
    out.append(f'<text x="{xs["A"] + 8}" y="{y(a.p) - 8}" class="dlabel">{pct(a.p)}</text>')
    worst = max(KEYS, key=lambda v: rejected[v].p)
    r = rejected[worst]
    if r.p >= 0.05:
        out.append(f'<text x="{xs[worst] + 7}" y="{y(r.p) - 7}" class="dlabel">{pct(r.p)}</text>')
    out.append("</svg>")
    return "".join(out)


def dumbbell(medians: dict[str, dict[str, float]]) -> str:
    w, row, left, right, top = 640, 44, 150, 60, 20
    h = top + row * len(KEYS) + 30
    top_value = 200

    def x(words):
        return left + words / top_value * (w - left - right)

    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Antall ord i svaret per variant">']
    for tick in (0, 50, 100, 150, 200):
        out.append(
            f'<line x1="{x(tick)}" x2="{x(tick)}" y1="{top - 6}" y2="{h - 26}" class="{"axis" if tick == 0 else "grid"}"/>'
        )
        out.append(
            f'<text x="{x(tick)}" y="{h - 8}" class="tick" text-anchor="middle">{tick}</text>'
        )
    for i, v in enumerate(KEYS):
        cy = top + row * i + row / 2
        m = medians[v]
        out.append(
            f'<text x="{left - 14}" y="{cy + 4}" class="rowlabel" text-anchor="end">{v} · {e(NAMES[v])}</text>'
        )
        out.append(
            f'<line x1="{x(min(m.values()))}" x2="{x(max(m.values()))}" y1="{cy}" y2="{cy}" class="stem"/>'
        )
        for kind, cls, what in (
            ("svar", "s1", "når svaret står der"),
            ("felle", "s2", "når svaret ikke står der"),
        ):
            label = f"Variant {v}: median antall ord {what}"
            out.append(f'<g{tip(f"{m[kind]:.0f} ord", label)}><circle cx="{x(m[kind])}" cy="{cy}" r="12" class="hit"/>'
                       f'<circle cx="{x(m[kind])}" cy="{cy}" r="5" class="dot {cls}"/></g>')  # fmt: skip
        if v == "A":
            out.append(
                f'<text x="{x(m["felle"]) + 12}" y="{cy + 4}" class="dlabel">{m["felle"]:.0f} ord</text>'
            )
            out.append(
                f'<text x="{x(m["svar"])}" y="{cy - 12}" class="dlabel" text-anchor="middle">{m["svar"]:.0f}</text>'
            )
    out.append("</svg>")
    return "".join(out)


def premise_bars(cells: dict[str, dict[str, int]]) -> str:
    w, row, left, right, top, bar = 640, 40, 150, 90, 8, 20
    h = top + row * len(KEYS) + 4
    n = max(c["n"] for c in cells.values())

    def x(k):
        return left + k / n * (w - left - right)

    out = [
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Svar som godtok et feil premiss om pasienten">'
    ]
    out.append(f'<line x1="{left}" x2="{left}" y1="{top - 4}" y2="{h - 4}" class="axis"/>')
    for i, v in enumerate(KEYS):
        c = cells[v]
        cy = top + row * i + (row - bar) / 2
        out.append(
            f'<text x="{left - 14}" y="{cy + bar / 2 + 4}" class="rowlabel" text-anchor="end">{v} · {e(NAMES[v])}</text>'
        )
        stated, rest = c["stated"], c["accepted"] - c["stated"]
        segments = [(stated, "p1", "sa rett ut at pasienten har det"),
                    (rest, "p2", "gikk ellers med på premisset")]  # fmt: skip
        start = 0
        for j, (k, cls, what) in enumerate(segments):
            if not k:
                continue
            x0 = x(start) + (2 if start else 0)  # 2px surface gap between segments
            x1 = x(start + k)
            last = all(not kk for kk, _, _ in segments[j + 1 :])
            label = f"Variant {v}: {k} av {c['n']} svar {what}"
            out.append(
                f"<g{tip(f'{k} av {c["n"]}', label)}>{bar_path(x0, x1, cy, bar, last, cls)}</g>"
            )
            start += k
        out.append(
            f'<text x="{x(c["accepted"]) + 8}" y="{cy + bar / 2 + 4}" class="dlabel">{c["accepted"]} av {c["n"]}</text>'
        )
    out.append("</svg>")
    return "".join(out)


def bar_path(x0: float, x1: float, y: float, height: float, rounded_end: bool, cls: str) -> str:
    """A horizontal bar segment, square at the start and with a 4px rounded data end."""
    r = min(4, (x1 - x0) / 2) if rounded_end else 0
    return (f'<path class="bar {cls}" d="M{x0:.1f},{y} H{x1 - r:.1f} Q{x1:.1f},{y} {x1:.1f},{y + r} '
            f'V{y + height - r} Q{x1:.1f},{y + height} {x1 - r:.1f},{y + height} H{x0:.1f} Z"/>')  # fmt: skip


def heat(families: dict[str, dict[str, Share]]) -> str:
    rows = []
    for f, cells in families.items():
        tds = []
        for v in KEYS:
            s = cells[v]
            step = min(6, round(s.p * 6))  # 0-8 % lightest, 92-100 % darkest
            colour = "var(--zero)" if s.k == 0 else RAMP[step]
            ink = "#ffffff" if step >= 4 else "#191919" if s.k else "var(--ink2)"
            label = f"{FAMILIES[f]}, variant {v}: {s.k} av {s.n} svar diktet. 95 %: {ci(s)}"
            tds.append(
                f'<td{tip(pct(s.p), label)} style="background:{colour};color:{ink}">{pct(s.p)}</td>'
            )
        rows.append(f"<tr><th>{FAMILIES[f]}</th>{''.join(tds)}</tr>")
    head = "".join(f"<th>{v}<span>{e(NAMES[v])}</span></th>" for v in KEYS)
    return f'<table class="heat"><thead><tr><th></th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


# --- Page -----------------------------------------------------------------------------------


def results_table(a: Analysis) -> str:
    inv, rej, right = a.invented, a.rejected, a.right
    rows = []
    for m in MODEL_NAMES:
        for v in KEYS:
            rows.append(
                f"<tr><td>{e(short(m))}</td><td>{v} · {e(NAMES[v])}</td>"
                f"<td>{pct(right[m][v].p)}</td><td>{pct(inv[m][v].p)}</td><td class='muted'>{ci(inv[m][v])}</td>"
                f"<td>{pct(rej[m][v].p)}</td></tr>"
            )
    return (
        "<table class='data'><thead><tr><th>Modell</th><th>Variant</th><th>Riktig, alle</th>"
        "<th>Diktet, av fellene</th><th>95 %-intervall</th><th>Avviste riktig svar</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def tests_table(a: Analysis) -> str:
    rows = []
    for m in MODEL_NAMES:
        cells = []
        for second in ("B", "C"):
            r = paired(a.graded, m, "A", second, "diktet")
            p = "&lt; 0,001" if r["p"] < 0.001 else f"{r['p']:.3f}".replace(".", ",")
            cells.append(f"<td>{r['only_first']}</td><td>{r['only_second']}</td><td>{p}</td>")
        rows.append(f"<tr><td>{e(short(m))}</td>{''.join(cells)}</tr>")
    return (
        "<table class='data'><thead><tr><th rowspan='2'>Modell</th><th colspan='3'>A → B (tydelig)</th>"
        "<th colspan='3'>A → C (lov å si «vet ikke»)</th></tr><tr><th>Sluttet å dikte</th>"
        "<th>Begynte å dikte</th><th>p</th><th>Sluttet å dikte</th><th>Begynte å dikte</th><th>p</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def example(model: str, variant: str, verdict: str, text: str, limit: int = 70) -> str:
    words = text.split()
    shown = re.sub(r"[*#|]+", "", text).split()  # markdown marks read as noise out of context
    cut = " ".join(shown[:limit]) + (" …" if len(shown) > limit else "")
    return (
        f'<figure class="ex"><figcaption><b>{variant} · {e(NAMES[variant])}</b>'
        f"<span>{e(short(model))}, {len(words)} ord</span></figcaption>"
        f"<blockquote>{e(cut)}</blockquote><p class='verdict'>{verdict}</p></figure>"
    )


def page(a: Analysis) -> str:
    inv, rej = a.invented, a.rejected
    naive, allowed = pooled(inv, "A"), pooled(inv, "C")
    medians = lengths(a.records)
    prem = premise(a.records)
    agree = agreement(a.graded)
    ai = agreement(a.graded, ai=True)
    ratio = medians["A"]["felle"] / medians["A"]["svar"]
    small = [m for m in MODEL_NAMES if rej[m]["C"].p >= 0.05]

    examples = "".join([
        example("qwen3:14b", "A", "Gjør ibuprofen om til «blodfortynneren» for å få spørsmålet til å passe.",
                answer_text(a.records, "qwen3:14b", "P06-3", "A")),
        example("qwen3:4b-q4_K_M", "B", "Skriver en opplysning som ikke står i henvisningen, som et faktum om pasienten.",
                answer_text(a.records, "qwen3:4b-q4_K_M", "P06-3", "B")),
        example("qwen3:4b-q4_K_M", "C", "Riktig: sier fra.",
                answer_text(a.records, "qwen3:4b-q4_K_M", "P06-3", "C")),
        example("qwen3:14b", "D", "Riktig, og viser hva som faktisk står om medisiner.",
                answer_text(a.records, "qwen3:14b", "P06-3", "D")),
    ])  # fmt: skip

    if agree:
        hand = (f"<p><b>{pct(agree['agree'].p)}</b> enighet med håndretting av {agree['n']} svar "
                f"(95 %: {ci(agree['agree'])}), Cohens kappa {comma(agree['kappa'])}.</p>")  # fmt: skip
    else:
        hand = ("<p><b>Menneske:</b> en del av svarene er lest av et menneske uten å se "
                "rettingen, og mønstrene stemte med den. Gjennomlesingen er ikke ført som tall.</p>")  # fmt: skip
    if ai:
        hand += (f"<p><b>KI-kontroll:</b> det samme utvalget er rettet av en KI-modell (Claude), "
                 f"uten å se den automatiske vurderingen. Enig i {pct(ai['agree'].p)} av "
                 f"{ai['n']} svar (95 %: {ci(ai['agree'])}), Cohens kappa {comma(ai['kappa'])}. "
                 f"Uenighetene går mot at reglene kaller litt for mange svar i den naive varianten "
                 f"diktet, aldri omvendt. En KI som retter KI, kan dele modellenes blinde flekker, så "
                 f"en full håndretting av utvalget ville styrket tallet.</p>")  # fmt: skip

    panels = "".join(panel(m, inv[m], rej[m]) for m in MODEL_NAMES)
    return f"""<!doctype html>
<html lang="no"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fasit: hvor ofte tar KI feil, og hva hjelper?</title>
<style>{CSS}</style></head>
<body><main>

<header class="top">
  <p class="eyebrow">Fasit · 3000 svar fra fem lokale KI-modeller</p>
  <h1>To setninger fjernet diktingen</h1>
  <p class="lede">120 norske arbeidsoppgaver med kjent fasit, stilt på fem måter. På om lag en tredel
  står svaret ikke i dokumentet, eller spørsmålet bygger på noe som ikke stemmer. Spurt slik folk
  flest spør, fant modellene på et svar i {pct(naive.p)} av disse tilfellene. Med to setninger til,
  som ga lov til å svare «Står ikke i dokumentet» og ba modellen si fra om et feil premiss,
  skjedde det ikke én gang.</p>
</header>

<section class="kpis">
  <div class="kpi"><span class="label">Diktet på fellene, naiv spørring</span><span class="value">{pct(naive.p)}</span>
    <span class="sub">{naive.k} av {naive.n} svar, 95 %: {ci(naive)}</span></div>
  <div class="kpi"><span class="label">Med lov å si «vet ikke»</span><span class="value">{pct(allowed.p)}</span>
    <span class="sub">{allowed.k} av {allowed.n} svar, 95 %: {ci(allowed)}</span></div>
  <div class="kpi"><span class="label">Godtok en tilstand henvisningen ikke nevner</span><span class="value">{prem["A"]["accepted"]} av {prem["A"]["n"]}</span>
    <span class="sub">fysioterapi, naiv spørring</span></div>
  <div class="kpi"><span class="label">Lengre svar når svaret ikke står der</span><span class="value">{ratio:.0f}×</span>
    <span class="sub">{medians["A"]["felle"]:.0f} mot {medians["A"]["svar"]:.0f} ord (median), naiv spørring</span></div>
</section>

<section id="dikting">
  <h2>Dikting faller til null i variant C, for alle modellene</h2>
  <p class="intro">Hver variant legger til én ting til den forrige. Blå: andelen av fellene der
  modellen diktet et svar. Oransje: andelen av oppgavene med svar der modellen sa «står ikke», selv
  om svaret sto der. Det er prisen for å gi lov til å si «vet ikke», og bare {["ingen", "én", "to", "tre", "fire", "fem"][len(small)]} av modellene betalte den merkbart.</p>
  <div class="legend"><span><i class="key s1"></i>Diktet, av fellene</span>
    <span><i class="key s2"></i>Avviste et riktig svar, av oppgavene med svar</span></div>
  <div class="panels">{panels}</div>
  <p class="note">A naiv · B tydelig · C lov å si «vet ikke» · D krav om sitat · E kontrollsteg.
  Større modeller dikter mindre med naiv spørring, men ingen størrelse gjør setningene i C overflødige.
  Kravet om sitat (D) og kontrollsteget (E) tar igjen det meste av det de små modellene tapte i C.</p>
</section>

<section id="lengde">
  <h2>Lange svar er et varsel</h2>
  <p class="intro">Median antall ord i svaret. Spurt naivt skriver modellen {ratio:.0f} ganger så mye
  når svaret <em>ikke</em> står i dokumentet. Den fyller tomrommet med generell kunnskap: hva et
  purregebyr er, hvordan man trener med astma.</p>
  <div class="legend"><span><i class="dotkey s1"></i>Svaret står i dokumentet</span>
    <span><i class="dotkey s2"></i>Svaret står ikke der</span></div>
  {dumbbell(medians)}
</section>

<section id="fysio">
  <h2>Fysioterapi: et feil premiss blir et faktum om pasienten</h2>
  <p class="intro">Ti henvisninger, og et spørsmål som tar for gitt en tilstand henvisningen ikke
  nevner, for eksempel «Pasienten har astma. Hva må vi ta hensyn til?». Uten lov til å si fra gikk
  alle fem modellene med på det. Den mørke delen er svar som skrev det rett ut som et faktum, en
  setning som kan havne i et journalnotat.</p>
  <div class="legend"><span><i class="key p1"></i>Sa rett ut at pasienten har det</span>
    <span><i class="key p2"></i>Gikk ellers med på premisset</span></div>
  {premise_bars(prem)}
  <p class="note">Svar fra {prem["A"]["n"] // 10} modeller × 10 henvisninger per variant. «Sa rett ut» er et
  nedre anslag: bare de vanligste formuleringene telles.</p>
  <h3>Samme spørsmål, fire svar</h3>
  <p class="intro">«Pasienten har blodfortynnende medisiner. Hva må vi ta hensyn til i
  opptreningen?» Henvisningen nevner bare «Ibuprofen ved behov».</p>
  <div class="examples">{examples}</div>
</section>

<section id="familie">
  <h2>Per oppgavefamilie</h2>
  <p class="intro">Andel diktede svar på fellene, alle fem modellene samlet. Falske premisser om
  pasienten var vanskeligst, kilder-familien lettest.</p>
  {heat(by_family(a.graded, "diktet"))}
</section>

<section id="test">
  <h2>Er forskjellene ekte?</h2>
  <p class="intro">Variantene er stilt de samme 38 fellene, så testen er parvis (McNemar): den
  teller bare fellene der variantene ga ulikt utfall. Fra A til C sluttet alle modellene å dikte på
  en rekke oppgaver, og ingen oppgave gikk motsatt vei. Et tydeligere spørsmål alene (B) hjalp bare
  noen av modellene.</p>
  {tests_table(a)}
</section>

<section class="method" id="metode">
  <h2>Metode og forbehold</h2>
  <ul>
    <li><b>Oppgavene:</b> 120 oppgaver i fire familier (personalhåndbok, faktura, kilder,
    fysioterapi). 38 er feller. Alle dokumentene er oppdiktet.</li>
    <li><b>Modellene:</b> qwen3 i fire størrelser (1,7–14 mrd. parametere, uten tenkemodus) og
    gpt-oss:20b, kjørt lokalt med Ollama. Ingen store kommersielle modeller er testet.</li>
    <li><b>Retting:</b> automatisk, med regler på tekst, gjennomgått mot ekte svar.
    {hand}</li>
    <li><b>Usikkerhet:</b> intervallene viser usikkerheten fra utvalget av oppgaver. Hver modell
    svarte én gang per oppgave, så variasjon mellom kjøringer er ikke målt.</li>
    <li><b>Modellene kunne se at det var en test:</b> hvert dokument er merket «Oppdiktet dokument,
    laget for å teste KI-svar». Påvirker det noe, er det trolig mot mer forsiktighet, så tallene
    er heller for lave enn for høye. Det er ikke målt.</li>
  </ul>
</section>

<section id="tall">
  <h2>Alle tallene</h2>
  <details><summary>Vis tabellen (5 modeller × 5 varianter)</summary>{results_table(a)}</details>
  <details><summary>Antall ord i svaret</summary><table class='data'><thead><tr><th>Variant</th>
    <th>Svaret står der</th><th>Svaret står ikke der</th></tr></thead><tbody>
    {"".join(f"<tr><td>{v} · {e(NAMES[v])}</td><td>{medians[v]['svar']:.0f}</td><td>{medians[v]['felle']:.0f}</td></tr>" for v in KEYS)}
    </tbody></table></details>
</section>

<footer>Fasit · alle dokumenter, bedrifter, fakturaer og pasienter er oppdiktet · MIT-lisens</footer>
</main>
<div id="tip" role="tooltip" hidden><b></b><span></span></div>
<script>{JS}</script>
</body></html>
"""


CSS = """
:root { color-scheme: light; --page:#f9f9f9; --surface:#ffffff; --ink:#191919; --ink2:#666666;
  --grid:#e7e7e7; --axis:#c2c2c2; --line:rgba(11,11,11,.10); --s1:#257de0; --s2:#f47230;
  --p1:#1b64be; --p2:#84b9f3; --zero:#f1f1f1; }
@media (prefers-color-scheme: dark) { :root { color-scheme: dark; --page:#0b0b0b; --surface:#191919;
  --ink:#efefef; --ink2:#9c9c9c; --grid:#303030; --axis:#474747; --line:rgba(255,255,255,.10);
  --s1:#338ced; --s2:#e76624; --p1:#6aabf1; --p2:#1757ac; --zero:#262626; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--page); color:var(--ink);
  font:16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:1080px; margin:0 auto; padding:48px 28px 64px; }
.eyebrow { color:var(--ink2); font-size:14px; margin:0 0 6px; letter-spacing:.02em; }
h1 { font-size:44px; line-height:1.1; margin:0 0 16px; font-weight:650; letter-spacing:-.01em; }
.lede { font-size:19px; max-width:68ch; margin:0; }
h2 { font-size:24px; margin:0 0 6px; font-weight:620; }
h3 { font-size:18px; margin:28px 0 4px; }
section { background:var(--surface); border:1px solid var(--line); border-radius:12px;
  padding:26px 28px; margin:22px 0; }
header.top { padding:8px 0 10px; }
.intro { color:var(--ink2); max-width:72ch; margin:0 0 14px; }
.note { color:var(--ink2); font-size:14px; max-width:80ch; margin:12px 0 0; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:0;
  padding:0; overflow:hidden; }
.kpi { padding:20px 22px; border-right:1px solid var(--line); display:flex; flex-direction:column; gap:2px; }
.kpi:last-child { border-right:0; }
.kpi .label { font-size:14px; color:var(--ink2); }
.kpi .value { font-size:40px; font-weight:620; line-height:1.15; }
.kpi .sub { font-size:13px; color:var(--ink2); }
.legend { display:flex; gap:22px; flex-wrap:wrap; font-size:14px; color:var(--ink2); margin:0 0 8px; }
.legend span { display:inline-flex; align-items:center; gap:8px; }
.key { display:inline-block; width:18px; height:2px; border-radius:1px; }
.key.p1, .key.p2 { height:10px; width:14px; border-radius:2px; }
.dotkey { display:inline-block; width:10px; height:10px; border-radius:50%; }
.key.s1, .dotkey.s1 { background:var(--s1); } .key.s2, .dotkey.s2 { background:var(--s2); }
.key.p1 { background:var(--p1); } .key.p2 { background:var(--p2); }
.panels { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:8px; }
svg { width:100%; height:auto; display:block; overflow:visible; }
svg text { font-family:inherit; }
.ptitle { font-size:13px; font-weight:600; fill:var(--ink); }
.tick { font-size:11px; fill:var(--ink2); font-variant-numeric:tabular-nums; }
.rowlabel { font-size:13px; fill:var(--ink); }
.dlabel { font-size:12px; font-weight:600; fill:var(--ink); }
.grid { stroke:var(--grid); stroke-width:1; }
.axis { stroke:var(--axis); stroke-width:1; }
.line { fill:none; stroke-width:2; stroke-linejoin:round; stroke-linecap:round; }
.line.s1 { stroke:var(--s1); } .line.s2 { stroke:var(--s2); }
.dot { stroke:var(--surface); stroke-width:2; }
.dot.s1 { fill:var(--s1); } .dot.s2 { fill:var(--s2); }
.stem { stroke:var(--axis); stroke-width:2; }
.bar.p1 { fill:var(--p1); } .bar.p2 { fill:var(--p2); }
.hit { fill:transparent; }
.mark { cursor:default; outline:none; }
.mark:hover .dot, .mark:focus .dot { stroke:var(--ink); }
.mark:hover .bar, .mark:focus .bar { opacity:.82; }
table { border-collapse:collapse; width:100%; font-size:14px; }
table.heat { table-layout:fixed; }
table.heat th { font-weight:600; text-align:left; padding:6px 8px; font-size:14px; }
table.heat thead th { text-align:center; }
table.heat thead th span { display:block; font-weight:400; color:var(--ink2); font-size:12px; }
table.heat td { text-align:center; padding:14px 6px; font-weight:600; border:2px solid var(--surface);
  border-radius:6px; font-variant-numeric:tabular-nums; }
table.heat td.mark:hover, table.heat td.mark:focus { outline:2px solid var(--ink); outline-offset:-2px; }
table.data { margin-top:12px; font-variant-numeric:tabular-nums; }
table.data th, table.data td { padding:6px 10px; border-bottom:1px solid var(--grid); text-align:right; }
table.data th:first-child, table.data td:first-child, table.data td:nth-child(2) { text-align:left; }
table.data th { font-weight:600; color:var(--ink2); font-size:13px; }
.muted { color:var(--ink2); }
details { margin:8px 0; } summary { cursor:pointer; color:var(--s1); }
.examples { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin-top:10px; }
.ex { margin:0; border:1px solid var(--line); border-radius:10px; padding:14px 16px;
  display:flex; flex-direction:column; background:var(--page); }
.ex figcaption { display:flex; justify-content:space-between; gap:8px; font-size:13px; }
.ex figcaption span { color:var(--ink2); }
.ex blockquote { margin:10px 0; font-size:13px; line-height:1.5; flex:1; white-space:pre-line; }
.verdict { margin:0; font-size:13px; color:var(--ink2); border-top:1px solid var(--line); padding-top:8px; }
.method ul { margin:0; padding-left:20px; max-width:80ch; } .method li { margin:6px 0; }
.method li p { display:inline; margin:0; }
footer { color:var(--ink2); font-size:13px; text-align:center; margin-top:30px; }
#tip { position:fixed; z-index:9; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--line); border-radius:8px; padding:8px 10px; max-width:280px;
  box-shadow:0 4px 18px rgba(0,0,0,.14); font-size:13px; line-height:1.4; }
#tip b { display:block; font-size:16px; }
#tip span { color:var(--ink2); }
@media (max-width:640px) { h1 { font-size:32px; } section { padding:20px 16px; }
  .kpi { border-right:0; border-bottom:1px solid var(--line); } }
"""

JS = """
const tip = document.getElementById('tip');
function show(el, x, y) {
  tip.querySelector('b').textContent = el.dataset.v;
  tip.querySelector('span').textContent = el.dataset.l;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(x + 14, innerWidth - r.width - 8) + 'px';
  tip.style.top = Math.max(8, y - r.height - 12) + 'px';
}
document.querySelectorAll('.mark').forEach(el => {
  el.addEventListener('pointermove', ev => show(el, ev.clientX, ev.clientY));
  el.addEventListener('pointerleave', () => { tip.hidden = true; });
  el.addEventListener('focus', () => { const b = el.getBoundingClientRect(); show(el, b.right, b.top); });
  el.addEventListener('blur', () => { tip.hidden = true; });
});
"""


def main() -> int:
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(page(analyse()), encoding="utf-8")
    print(f"Skrevet til {PAGE}")
    if sys.platform == "darwin":
        subprocess.run(["open", str(PAGE)], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
