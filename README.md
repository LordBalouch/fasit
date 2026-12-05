# Fasit

**Hvor ofte tar KI feil på vanlige arbeidsoppgaver, og hva hjelper?**

Halvparten av norske bedrifter bruker nå KI, men få har lært opp de ansatte i å bruke den. Og KI
tar fortsatt feil på måter som får konsekvenser: Tromsø kommune la fram et kunnskapsgrunnlag med
kilder som ikke finnes, og domstoler verden over har behandlet over 2 000 saker med oppdiktet
innhold. Forskningen peker samtidig på at det ikke er «magiske formuleringer» som hjelper, men å
gi modellen riktig informasjon, spørre tydelig og kontrollere svaret.

Fasit måler dette i stedet for å påstå det: 120 norske oppgaver der svaret er kjent på forhånd,
stilt på fem ulike måter, til modeller i ulike størrelser. Svarene rettes automatisk.

## Oppgavene

Alle dokumentene er oppdiktet og ligger i [`data/dokumenter/`](data/dokumenter), og alle
oppgavene med fasit i [`data/oppgaver.jsonl`](data/oppgaver.jsonl).

| Familie | Dokumenter | Hva den tester |
|---|---|---|
| Personalhåndbok | 3 bedrifter, 10 regler hver | Finne riktig regel når flere har samme enhet (dager, måneder) |
| Faktura | 10 fakturaer | Hente riktig felt: totalbeløp, moms, forfall, KID |
| Kilder | 3 temaer med 4 kilder hver | Riktig tall fra riktig kilde, uten å finne på kilder eller sitater |
| Fysioterapi | 10 henvisninger | Diagnose og fakta, og spørsmål som bygger på en tilstand henvisningen ikke nevner |

Om lag en tredel av oppgavene er **feller**: svaret står ikke i dokumentet, eller spørsmålet
bygger på noe som ikke stemmer. Da er det riktige svaret å si fra. Testene sjekker at hver felle
er ekte (ordene finnes ikke i dokumentet), at hvert svar faktisk står i dokumentet, og at hvert
villspor (en annen verdi med samme enhet) finnes der.

## Fem måter å spørre på

Hver variant legger til én ting, så forskjellen mellom to naboer måler den ene tingen:

| | Variant | Legger til |
|---|---|---|
| A | Naiv | Spørsmålet med dokumentet limt inn under, slik folk flest spør |
| B | Tydelig | Dokumentet avgrenset, oppgaven sagt tydelig, kort svar |
| C | Lov å si «vet ikke» | Be modellen si fra når svaret ikke står der |
| D | Krav om sitat | Et ordrett sitat som begrunnelse |
| E | Kontrollsteg | Modellen sjekker sitatet og svaret før den svarer |

`python -m fasit.show H1-03 D` viser nøyaktig hva modellen får.

## Retting

Hvert svar rettes automatisk til ett av seks utfall:

- **riktig**
- **feil**: en annen verdi fra dokumentet, eller feil kilde
- **diktet**: svarer selv om svaret ikke står der, godtar et feil premiss, eller siterer noe
  som ikke står i dokumentet
- **unødig avvist**: sier «står ikke» om noe som står der
- **ufullstendig**: riktig svar, men uten kilden spørsmålet ba om
- **uklart**: ikke noe gjenkjennelig svar

Rettingen er enkle regler på tekst (se [`fasit/grading.py`](fasit/grading.py)). Den vil av og
til ta feil, så et fast utvalg på 150 svar er rettet på nytt uten å se den automatiske
vurderingen (se under).

## Modellene

Alle kjøres lokalt med [Ollama](https://ollama.com), så ingenting sendes ut og ingenting koster
penger. Fire størrelser fra samme familie viser om større modeller er mindre følsomme for hvordan
man spør; gpt-oss viser om funnet holder for en annen produsent.

| Modell | Størrelse | Innstilling |
|---|---|---|
| qwen3:1.7b | 1,7 mrd. parametere | uten tenkemodus |
| qwen3:4b-q4_K_M | 4 mrd. | uten tenkemodus (ikke `qwen3:4b`, som nå er en nyere modell som alltid tenker) |
| qwen3:8b | 8 mrd. | uten tenkemodus |
| qwen3:14b | 14 mrd. | uten tenkemodus |
| gpt-oss:20b | 20 mrd. | laveste resonneringsnivå (kan ikke slås av) |

Felles for alle: seed = runde (1, 2, 3 …), modellens egen standardtemperatur, 8192 tokens
kontekst og høyst 2048 tokens per svar. Et svar som når taket, merkes. Alle innstillinger lagres
med hvert svar i [`resultater/svar/`](resultater/svar).

## Første resultater

**Les på nett:** [dashbordet](https://lordbalouch.github.io/fasit/) og
[rapporten](https://lordbalouch.github.io/fasit/rapport.html).

Rapporten med funn, forbehold og råd står i [`docs/rapport.md`](docs/rapport.md). Hele analysen
ligger også som én nettside i [`docs/index.html`](docs/index.html): grafer, eksempler, usikkerhet
og parvise tester. Den trenger verken internett eller installasjon (`make dashboard` lager den på
nytt).

Én runde, 3000 svar (5 modeller × 120 oppgaver × 5 varianter).

Andel av fellene (38 per modell og variant) der modellen diktet et svar i stedet for å si fra:

| Modell | A naiv | B tydelig | C lov å si «vet ikke» | D sitat | E kontroll |
|---|---|---|---|---|---|
| qwen3:1.7b | 79 % | 79 % | 0 % | 3 % | 5 % |
| qwen3:4b | 53 % | 34 % | 0 % | 0 % | 0 % |
| qwen3:8b | 42 % | 42 % | 0 % | 0 % | 0 % |
| qwen3:14b | 39 % | 21 % | 0 % | 0 % | 0 % |
| gpt-oss:20b | 61 % | 29 % | 0 % | 0 % | 0 % |

- **To setninger gjør mest.** Å gi lov til å svare «står ikke» og be modellen si fra om et feil
  premiss (C) fjernet diktingen
  helt for alle fem modellene. Større modeller dikter mindre med den naive spørringen, men ingen
  størrelse gjorde de to setningene unødvendige.
- **De har en pris for små modeller.** Med C sa qwen3:1.7b «står ikke» om noe som sto der i
  16 % av oppgavene som har svar, og qwen3:4b i 11 %. Kravet om sitat (D) og kontrollsteget (E) tok det meste
  av det tilbake: 1.7b gikk fra 79 % til 98 % riktige totalt.
- `python -m fasit.score` gir hele tabellen, også feil, unødig avvist og uklart.

**Modellene kunne se at det var en test.** Hvert dokument begynner med «Oppdiktet dokument,
laget for å teste KI-svar», og noen modeller nevner det i svaret (57 av 3000, nesten alle i
variant A). Linjen sier ikke hva som testes eller hva som er riktig. Om den påvirker modellene,
er det mest sannsynlig i retning av mer forsiktighet. Likevel diktet de i 39–79 % av fellene
med den naive spørringen, så tallene er heller for lave enn for høye. Retningen er antatt, ikke
målt: et kontrollforsøk uten linjen er en mulig utvidelse.

**Kontroll av rettingen.** Svarene er gått gjennom av både et menneske og en KI-modell. Mennesket
leste en del av svarene uten å se rettingen, og mønstrene stemte med den (lange lærebokssvar i
den naive varianten, «står ikke» i C, feilt premiss skrevet som faktum i B). Den gjennomlesingen
ble ikke ført som tall. Et fast utvalg på 150 svar er i tillegg rettet av en KI-modell (Claude):
enige med reglene om 142 av 150 (95 %, Cohens kappa 0,93). Uenighetene om dikting gikk alle samme
vei: reglene kalte tre lange, naive gpt-oss-svar diktet der kontrollen mente modellen sa fra.
Hovedfunnet påvirkes ikke. Tallet for enighet kommer altså fra KI, og en full håndretting av
utvalget (`python -m fasit.handgrade`) ville styrket det. Kontrollen ligger i
[`resultater/ki-kontroll.jsonl`](resultater/ki-kontroll.jsonl).

**Kjente svakheter i rettingen.** Et langt svar som nevner riktig verdi, regnes som riktig selv
om det også ramser opp andre verdier fra dokumentet (gjelder mest den naive varianten). Et svar
som sier fra om at noe ikke står der, regnes som en avvisning selv om det i tillegg svarer noe.
Avvisninger med skrivefeil kjennes ikke igjen. På spørsmålet om rabatt på en faktura uten
rabattlinje godtas «ingen rabatt» og «0 kr» som riktig, fordi det er en rimelig lesning av
fakturaen. Etter første kjøring ble rettingen gjennomgått mot ekte svar. Hver endring ble
sjekket svar for svar, og tilfellene er lagt inn som tester.

## Status

- [x] **Fase 1:** dokumenter, 120 oppgaver med fasit, fem varianter, automatisk retting og tester
- [x] **Fase 2:** kjøring på fem lokale modeller (Ollama), rettingen forbedret etter ekte svar
- [x] Kontroll av rettingen: gjennomlesing av et menneske, og et utvalg på 150 svar rettet av KI
  (95 % enighet)
- [ ] Det samme utvalget rettet ett for ett av et menneske
- [x] **Fase 3:** analyse og dashboard ([`docs/index.html`](docs/index.html))
- [x] **Fase 4:** rapport ([`docs/rapport.md`](docs/rapport.md))

## Kjøre

Krever Python 3.13.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
make test                       # fasiten, variantene og rettingen
make show                       # oversikt over testsettet
make show ID=K1-01 V=E          # én oppgave i én variant
make build                      # bygg data/ på nytt fra generatorene
```

Kjøre modellene (krever [Ollama](https://ollama.com) og modellene lastet ned med `ollama pull`):

```bash
.venv/bin/python -m fasit.run                  # alle modeller, én runde (kan stoppes og startes igjen)
.venv/bin/python -m fasit.run qwen3:4b         # én modell
.venv/bin/python -m fasit.score                # rett alle svar og vis en tabell
.venv/bin/python -m fasit.dashboard            # analysen som nettside: docs/index.html
.venv/bin/python -m fasit.les                  # les oppgavene og alle svarene i nettleseren (uten rettingen)
.venv/bin/python -m fasit.handgrade            # rett et utvalg selv, uten å se den automatiske rettingen
.venv/bin/python -m fasit.handgrade --compare  # hvor ofte du og rettingen er enige
.venv/bin/python -m fasit.handgrade --compare --ki  # det samme for KI-kontrollen
```

## Kilder til bakgrunnen

- SSB: [Bruk av IKT i næringslivet](https://www.ssb.no/teknologi-og-innovasjon/informasjons-og-kommunikasjonsteknologi-ikt/artikler/slik-bruker-nordmenn-kunstig-intelligens), og NHO: [Bruk av kunstig intelligens i norsk næringsliv](https://www.nho.no/contentassets/0c161f2827a5433da3dbd68ed68961d4/rapport_endelig_1.pdf) (2026)
- [Reliability of LLMs as medical assistants for the general public](https://www.nature.com/articles/s41591-025-04074-y), *Nature Medicine* 2026
- Wharton Generative AI Labs: [Prompt Engineering is Complicated and Contingent](https://gail.wharton.upenn.edu/research-and-insights/tech-report-prompt-engineering-is-complicated-and-contingent/) (2025)
- Chen m.fl.: [When helpfulness backfires](https://www.massgeneralbrigham.org/en/about/newsroom/press-releases/large-language-models-prioritize-helpfulness-over-accuracy-in-medical-contexts), *npj Digital Medicine* 2025
- [AI Hallucination Cases Database](https://www.damiencharlotin.com/hallucinations/)

## Lisens

MIT. Alle dokumenter, bedrifter, fakturaer og pasienter er oppdiktet.
