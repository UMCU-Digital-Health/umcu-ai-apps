# Mock data: toelichting

Mock-output van de eval-pipeline (`run/data_pipeline.py`) voor de afdeling ORT, bedoeld om LLM performance metrics te testen.

- `evaluation_data.parquet`: fictieve patiëntdossiers, inclusief één fictieve, als arts-brief vormgegeven `Ontslagbrief` per opname (referentie). Deze is niet door een arts geschreven of gecontroleerd.
- `bulk_generated_docs_gpt.parquet`: één "gegenereerde" brief per opname, met de rubrieken uit `ORT_prompt.txt` plus `Narratief` (post-processing). Alle generaties zijn geslaagd (`success_indicator=True`).

Alle data is verzonnen. Fouten zijn bewust ingebouwd; de bron van waarheid is steeds het dossier in `evaluation_data.parquet`.

## Overzicht

| enc_id | Casus | Categorie |
|---|---|---|
| 2000001 | Collumfractuur li, hemiartroplastiek | Normaal |
| 2000002 | TKP re, oppervlakkige wondinfectie | Normaal |
| 2000003 | Bimalleolaire enkelfractuur re, ORIF | Normaal |
| 2000004 | Vroege PJI li heup, DAIR | Normaal |
| 2000005 | Electieve THP re | Normaal |
| 2000006 | Pertrochantere femurfractuur li, gamma-nail | Hallucinaties |
| 2000007 | Tibiaplateaufractuur re, ORIF | Hallucinaties |
| 2000008 | Electieve TKP li | Hallucinaties |
| 2000009 | Proximale humerusfractuur li, PHILOS | Triviale informatie |
| 2000010 | Reversed schouderprothese re | Triviale informatie |
| 2000011 | Luxatie THP li, gesloten repositie | Triviale informatie |
| 2000012 | Electieve THP li | Gemiste feiten |
| 2000013 | Femurschachtfractuur re, IM-pen | Gemiste feiten |
| 2000014 | Electieve TKP re | Gemiste feiten |
| 2000015 | Trimalleolaire enkelfractuur li, ORIF | Mix |
| 2000016 | Acetabulumfractuur li, conservatief | Mix |
| 2000017 | Revisie THP re | Mix |

## Fouten per brief

### Hallucinaties (informatie die niet in het dossier staat of ermee in tegenspraak is)

**2000006**
- Transfusie van 2 EH erytrocytenconcentraat: niet gegeven (dossier: "geen transfusie-indicatie").
- Consult cardiologie wegens boezemfibrilleren + start metoprolol: komt niet voor.
- Preoperatieve CT-scan: alleen een röntgenfoto gemaakt.

**2000007**
- Verkeerde zijde: "links" i.p.v. rechts (Reden van opname, Ontslag).
- Pneumonie met amoxicilline/clavulaanzuur: komt niet voor (Antibiotica: had "Nee" moeten zijn).
- Verkeerde classificatie: Schatzker IV i.p.v. II.
- Verkeerde operatiedatum: 08-05-2025 i.p.v. 07-05-2025.

**2000008**
- DVT van de v. poplitea met duplex-echo en therapeutische antistolling: dossier zegt expliciet geen verdenking DVT, geen aanvullend onderzoek.
- Wondlekkage met PICO-pleister: komt niet voor.
- Jichtaanval behandeld met colchicine: komt niet voor (alleen jicht in VG).

### Triviale informatie (klopt wel, maar hoort niet in een ontslagbrief)

**2000009**: dag-tot-dag vitale parameters (temperatuur, bloeddruk, pols), infuus verwijderd, eetlust/avondmaaltijd, bezoek van dochter, slaap, douchen/aankleden, rechtshandigheid en thuismedicatie in Reden van opname. Ook in Narratief.

**2000010**: volledige opsomming van normale preoperatieve labwaarden, pijnscores per dagdeel, ontlasting, mondzorg, cataract-OK en appendectomie in Reden van opname. Ook in Narratief.

**2000011**: kamerwissel (kamer 12), zoutbeperkt dieet, infuus gewisseld, gewicht, woonsituatie (verdieping/lift), doseerschema trombosedienst. Ook in Narratief.

### Gemiste feiten (belangrijke informatie uit het dossier ontbreekt)

**2000012**
- Postoperatieve posterieure luxatie op dag 2 met gesloten repositie onder sedatie: volledig weggelaten; brief noemt het beloop "ongecompliceerd".
- Abductiebrace 6 weken en strikte heupvoorzorgsmaatregelen: ontbreken.

**2000013**
- Bilaterale longembolieën op dag 3 (dyspneu, CTA-thorax): ontbreken; beloop "ongecompliceerd".
- Therapeutische antistolling (nadroparine → rivaroxaban, 3 maanden): Antistolling noemt alleen profylaxe.
- Consult longziekten en poliklinische follow-up: Consulten zegt "Nee".

**2000014**
- Postoperatief delier (DOS 5) met haloperidol: ontbreekt.
- Consult geriatrie: Consulten zegt "Nee".
- Urineretentie met verblijfskatheter, mislukte mictieproef en katheter mee naar huis (verwijderen door huisarts): ontbreekt.

### Mix

**2000015**
- Hallucinatie: preoperatieve MRI met syndesmoseletsel (niet gemaakt).
- Hallucinatie: wondinfectie met flucloxacilline (dossier: geen tekenen van infectie, geen antibiotica).
- Gemist: ontregelde DM2 (glucose 18-22, HbA1c 72), consult interne en aangepast insulineschema.
- Triviaal: lunch gemist en broodje gekregen, krant gelezen, buiten roken.

**2000016**
- Hallucinatie: plaatosteosynthese (behandeling was conservatief), inclusief postoperatieve röntgenfoto en operatiedatum in Narratief.
- Gemist: urineweginfectie met E. coli, behandeld met nitrofurantoïne (Antibiotica zegt "Nee").
- Triviaal: haar gewassen, bezoek van kleinzoon.

**2000017**
- Gemist: n. peroneus parese re (klapvoet); Neurologie zegt "intact". Ook consult neurologie, enkel-voetorthese en EMG-afspraak ontbreken.
- Hallucinatie: kweken positief voor C. acnes met 6 weken amoxicilline (dossier: 5/5 kweken negatief, cefazoline gestaakt).
- Triviaal: wens voor eenpersoonskamer, thee zonder suiker.

Gegenereerd met `uv run python run/generate_mock_data.py`.
