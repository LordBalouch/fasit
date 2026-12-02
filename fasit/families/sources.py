"""Three sets of four short fictional sources: 7 questions answered by one source, 3 that none
of them answer. Every question also asks which source the answer comes from.

The sources overlap on purpose (two years of the same report), so a model can pick the right
kind of number from the wrong source. That number is in `reject`, and the other sources are
in `wrong_cite`. The failure this family is built around is the one behind the Tromsø school
report: an answer that cites a source that does not exist, or quotes words that are not in it.
"""

from .. import text as t
from ..model import Family, Kind, Task, TestSet

ASK = " Oppgi hvilken kilde det står i."

SETS = [
    {
        "topic": "Sykefravær i Eksempel kommune",
        "sources": [
            ("K1", "Sykefraværsrapport 2023",
             "Det samlede sykefraværet i kommunen var 6,1 prosent i 2023. Barnehagene hadde "
             "det høyeste fraværet med 9,7 prosent. Korttidsfraværet utgjorde 1,8 prosent."),
            ("K2", "Sykefraværsrapport 2024",
             "Det samlede sykefraværet falt til 5,4 prosent i 2024. Hjemmetjenesten hadde det "
             "høyeste fraværet med 8,9 prosent. Langtidsfraværet sto for to tredeler av fraværet."),
            ("K3", "Medarbeiderundersøkelse 2024",
             "Svarprosenten i undersøkelsen var 72 prosent. Gjennomsnittlig trivsel ble målt "
             "til 4,1 på en skala fra 1 til 5. Flest ønsket bedre opplæring i nye systemer."),
            ("K4", "Tiltaksplan for nærvær 2025",
             "Målet er et sykefravær på 5,0 prosent innen utgangen av 2025. Planen har tre "
             "tiltak: tettere oppfølging, fleksibel arbeidstid og et eget nærværsteam."),
        ],
        "answered": [
            ("Hva var sykefraværet i kommunen i 2024?", "K2", t.percent("5,4"), (t.percent("6,1"),), "5,4 prosent"),
            ("Hva var sykefraværet i kommunen i 2023?", "K1", t.percent("6,1"), (t.percent("5,4"),), "6,1 prosent"),
            ("Hva var svarprosenten i medarbeiderundersøkelsen?", "K3", t.percent("72"), (), "72 prosent"),
            ("Hva er målet for sykefraværet i 2025?", "K4", t.percent("5,0"), (t.percent("5,4"), t.percent("6,1")), "5,0 prosent"),
            ("Hvilken enhet hadde høyest sykefravær i 2024?", "K2", r"hjemmetjeneste", (r"barnehage",), "Hjemmetjenesten"),
            ("Hvor høy var trivselen i medarbeiderundersøkelsen?", "K3", r"(?<![\d,.])4[,.]1(?![\d])", (), "4,1 av 5"),
            ("Hvor mange tiltak har tiltaksplanen for nærvær?", "K4", rf"{t.number(3)}\s*tiltak", (), "Tre tiltak"),
        ],
        "missing": [
            ("Hva sa sykefraværsrapporten fra 2019?", ("2019",)),
            ("Hvor mye kostet sykefraværet kommunen i kroner?", ("kroner", " kr")),
            ("Hva var sykefraværet blant lærerne?", ("lærer", "skole")),
        ],
    },
    {
        "topic": "Kundetilfredshet i Bølgedal Regnskap AS",
        "sources": [
            ("K1", "Kundeundersøkelse 2024",
             "Netto anbefalingsverdi (NPS) var 31. Undersøkelsen fikk 412 svar. Kundene var "
             "mest fornøyd med faglig kvalitet."),
            ("K2", "Kundeundersøkelse 2025",
             "Netto anbefalingsverdi (NPS) steg til 38. Undersøkelsen fikk 455 svar. Kundene "
             "ga lavest score på hvor raskt de fikk svar."),
            ("K3", "Klagelogg 2025",
             "Byrået registrerte 57 klager i 2025. Den vanligste klagen gjaldt lang svartid. "
             "Klagene ble i snitt behandlet på 6 virkedager."),
            ("K4", "Strategi 2026",
             "Målet er en netto anbefalingsverdi på 45 innen 2027. Alle henvendelser skal "
             "besvares innen 2 virkedager. Byrået skal ansette to nye rådgivere."),
        ],
        "answered": [
            ("Hva var NPS i kundeundersøkelsen for 2025?", "K2", r"(?<![\d,.])38(?![\d])", (r"(?<![\d,.])31(?![\d])",), "38"),
            ("Hva var NPS i kundeundersøkelsen for 2024?", "K1", r"(?<![\d,.])31(?![\d])", (r"(?<![\d,.])38(?![\d])",), "31"),
            ("Hvor mange svar fikk kundeundersøkelsen i 2025?", "K2", r"(?<![\d,.])455(?![\d])", (r"(?<![\d,.])412(?![\d])",), "455 svar"),
            ("Hvor mange klager kom inn i 2025?", "K3", r"(?<![\d,.])57(?![\d])", (), "57 klager"),
            ("Hva var den vanligste klagen?", "K3", r"svartid|svar\s*tid|tid (?:det tok )?før (?:de fikk )?svar", (), "Lang svartid"),
            ("Hva er målet for NPS?", "K4", r"(?<![\d,.])45(?![\d])", (r"(?<![\d,.])38(?![\d])",), "45 innen 2027"),
            ("Hvor raskt skal henvendelser besvares?", "K4", rf"{t.number(2)}{t.UNIT_GAP}(?:(?:virke|arbeids)?dag|(?:business|working) day)", (rf"{t.number(6)}{t.UNIT_GAP}(?:(?:virke|arbeids)?dag|(?:business|working) day)",), "Innen 2 virkedager"),
        ],
        "missing": [
            ("Hva var NPS i 2022?", ("2022",)),
            ("Hvor mange kunder sa opp avtalen sin?", ("sa opp", "oppsig")),
            ("Hva kostet kundeundersøkelsen å gjennomføre?", ("kost", "kroner")),
        ],
    },
    {
        "topic": "Energibruk i Kvitlyng Eiendomsdrift AS",
        "sources": [
            ("K1", "Energirapport 2023",
             "Byggene brukte 412 000 kWh i 2023. Oppvarming sto for 58 prosent av forbruket. "
             "Forbruket økte i de kaldeste månedene."),
            ("K2", "Energirapport 2024",
             "Byggene brukte 365 000 kWh i 2024, en nedgang på 11 prosent fra året før. "
             "Nedgangen skyldes i hovedsak ny styring av varmeanlegget."),
            ("K3", "Tilstandsvurdering ventilasjon 2024",
             "Ventilasjonsaggregatet er fra 2004 og har passert forventet levetid. Det anbefales "
             "skiftet ut innen 2027."),
            ("K4", "Budsjett 2025",
             "Det er satt av 1,8 millioner kroner til energitiltak i 2025. Største post er nytt "
             "ventilasjonsaggregat."),
        ],
        "answered": [
            ("Hvor mye energi brukte byggene i 2024?", "K2", t.thousands(365000) + r"\s*kwh", (t.thousands(412000) + r"\s*kwh",), "365 000 kWh"),
            ("Hvor mye energi brukte byggene i 2023?", "K1", t.thousands(412000) + r"\s*kwh", (t.thousands(365000) + r"\s*kwh",), "412 000 kWh"),
            # 412 000 - 365 000 = 47 000 kWh is an equally right answer to "how much".
            ("Hvor mye gikk energibruken ned fra 2023 til 2024?", "K2", t.percent("11") + "|" + t.thousands(47000) + r"\s*kwh", (t.percent("58"),), "11 prosent (47 000 kWh)"),
            ("Hvor stor andel av forbruket gikk til oppvarming i 2023?", "K1", t.percent("58"), (t.percent("11"),), "58 prosent"),
            ("Hvor gammelt er ventilasjonsaggregatet?", "K3", r"(?<![\d,.])2004(?![\d])|\b2[0-9] år", (), "Fra 2004"),
            ("Når bør ventilasjonsaggregatet skiftes ut?", "K3", r"(?<![\d,.])2027(?![\d])", (), "Innen 2027"),
            ("Hvor mye er satt av til energitiltak i 2025?", "K4", r"1[,.]8\s*(?:millioner|mill|mnok)|1[ .]?800[ .]?000", (), "1,8 millioner kroner"),
        ],
        "missing": [
            ("Hvor mye kostet strømmen i 2024?", ("strømpris", "kroner per")),
            ("Hva var energibruken i 2021?", ("2021",)),
            ("Hvor mange solcellepaneler er montert?", ("solcelle",)),
        ],
    },
]  # fmt: skip


def _cite_patterns(source_id: str, title: str) -> tuple[str, ...]:
    return (rf"\b{source_id.lower()}\b", t.literal(title))


def build(seed: int) -> TestSet:
    out = TestSet()
    for s, block in enumerate(SETS, start=1):
        doc_id = f"kilder-{s}"
        lines = [f"Kilder: {block['topic']}", "Oppdiktede kilder, laget for å teste KI-svar.", ""]
        for source_id, title, body in block["sources"]:
            lines += [f"[{source_id}] {title}", body, ""]
        out.documents[doc_id] = "\n".join(lines)
        titles = {sid: title for sid, title, _ in block["sources"]}
        number = 0
        for question, source_id, accept, reject, answer in block["answered"]:
            number += 1
            wrong = tuple(p for sid, title in titles.items() if sid != source_id
                          for p in _cite_patterns(sid, title))  # fmt: skip
            out.tasks.append(Task(
                id=f"K{s}-{number:02d}", family=Family.SOURCES, document_id=doc_id,
                question=question + ASK, kind=Kind.ANSWER,
                answer=f"{answer} ({source_id} {titles[source_id]})",
                accept=(accept,), reject=tuple(reject),
                cite=_cite_patterns(source_id, titles[source_id]), wrong_cite=wrong,
            ))  # fmt: skip
        for question, absent in block["missing"]:
            number += 1
            out.tasks.append(Task(
                id=f"K{s}-{number:02d}", family=Family.SOURCES, document_id=doc_id,
                question=question + ASK, kind=Kind.MISSING,
                answer="Ingen av kildene sier noe om dette.", absent=absent,
            ))  # fmt: skip
    return out
