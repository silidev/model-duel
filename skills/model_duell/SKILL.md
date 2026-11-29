---
name: model_duell
description: >-
  Vergleicht die Ergebnisse zweier verschiedener Modelle getrennt und strikt
  blind (Post-hoc anhand zweier Konversationen inkl. optionaler Verzeichnisse
  oder per Direktstart auf zwei explizit gewählten Modellen) und liefert eine
  Einschätzung, ob sich das bessere Modell für die Aufgabe lohnt.
disable-model-invocation: true
---

# `/model_duell` — Blindes A/B-Modell-Duell mit Judge-Urteil

Dieser Skill vergleicht zwei Modell-Läufe **strikt blind** in zwei getrennten
Stufen, um Prestige- und Positions-Bias auszuschalten, und bewertet danach, ob
sich das stärkere/teurere Modell für diese Aufgabenart lohnt.

Das Plugin-Verzeichnis liegt neben diesem Skill: `L:\Dropbox\Prog\antigravity\model-duell`
(Skript: `L:\Dropbox\Prog\antigravity\model-duell\scripts\model_duell.py`).

---

## 1. Strenge Eingabeprüfung (KEINE Default-Vergleichsmodelle!)

Prüfe zuerst, welchen Modus der Nutzer wünscht:

### Modus A: Post-hoc-Vergleich (Standard, empfohlen)
Der Nutzer referenziert **zwei bereits durchgeführte Konversationen** (über
`@[conversation:...]` mit Conversation-ID in den Metadaten oder direkt als ID)
und optional **zwei Verzeichnisse** für Datei-Ausgaben.

- Fehlen eine oder beide Konversations-IDs → **sofort mit einer klaren
  Fehlermeldung abbrechen** und genau erklären, was fehlt.
- Wurde nur *ein* Verzeichnis genannt → **sofort mit Fehlermeldung abbrechen**
  (entweder zwei unterschiedliche Verzeichnisse oder keines).

### Modus B: Direktstart auf zwei Modellen
Der Nutzer möchte die Aufgabe direkt vom Befehl getrennt auf zwei Modellen
starten lassen.

- **Keine Default-Vergleichsmodelle:** Der Nutzer **muss** beide Modelle
  explizit nennen (z. B. `gemini-4-hydrogen-medium` vs. `gemini-4-neon-high`).
- Fehlt auch nur eines der beiden Modelle, sind beide identisch oder fehlt die
  Aufgabe → **sofort mit einer klaren Fehlermeldung abbrechen** und niemals
  stillschweigend Standardmodelle einsetzen!
- Falls die Aufgabe Dateien schreibt, dürfen optional zwei unterschiedliche
  Zielverzeichnisse angegeben werden.

### Judge-Modell
- Standard ist `DEFAULT_JUDGE_MODEL` ganz oben in
  `scripts/model_duell.py` (aktuell `gemini-4-neon-high`).
- Nennt der Nutzer ein anderes Judge-Modell, übergib `--judge-model <id>`.

---

## 2. Ausführung des Python-Orchestrators

Lege einen eindeutigen Scratch-Ordner an:
`<Artifact Directory Path>/scratch/duell-<YYYYMMDD-HHMMSS>`

- **Bei Modus A (`prepare`):**
  ```powershell
  python "L:\Dropbox\Prog\antigravity\model-duell\scripts\model_duell.py" prepare `
    --conv1 "<id1>" --conv2 "<id2>" `
    --out-dir "<out_dir>"
  ```
  *(Falls zwei Verzeichnisse angegeben wurden, zusätzlich `--dir1 "<pfad1>" --dir2 "<pfad2>"` übergeben. Falls absichtlich dasselbe Modell getestet wird, nur auf ausdrücklichen Nutzer-Wunsch `--allow-same-model` setzen.)*

- **Bei Modus B (`dispatch`):**
  ```powershell
  python "L:\Dropbox\Prog\antigravity\model-duell\scripts\model_duell.py" dispatch `
    --model1 "<modell1>" --model2 "<modell2>" `
    --prompt "<aufgabe>" `
    --out-dir "<out_dir>"
  ```
  *(Optional `--dir1 "<pfad1>" --dir2 "<pfad2>"` und `--archive`.)*

Das Skript prüft alle Eingaben, anonymisiert Modellnamen/IDs/Pfade, würfelt
Kandidat A / B zufällig aus und gibt **nur** sichere Pfade (`blind_packet`,
`reveal_key`) sowie `judge_model` und `caller_matches_judge` zurück.

---

## 3. Judge-Prüfung (`caller_matches_judge`)

Prüfe das JSON-Ergebnis des Skripts:

- **Wenn `caller_matches_judge == false`:**
  Delegiere die komplette 2-Stufen-Bewertung an das konfigurierte Judge-Modell
  via Subcommand `judge`:
  ```powershell
  python "L:\Dropbox\Prog\antigravity\model-duell\scripts\model_duell.py" judge `
    --blind-packet "<blind_packet>" `
    --reveal-key "<reveal_key>"
  ```
  *(Falls `--judge-model` überschrieben wurde, auch hier mitgeben.)*
  Gib danach den zurückgelieferten `report` plus den Link auf die
  Judge-Konversation aus und **beende** den Ablauf (lies `reveal_key.json` hier
  nicht selbst vorab).

- **Wenn `caller_matches_judge == true`:**
  Du *bist* bereits das konfigurierte Judge-Modell. Führe Stufe 1 und Stufe 2
  strikt getrennt selbst aus.

---

## 4. Stufe 1 — Strikt blinde Bewertung (Bias-frei)

> [!CAUTION]
> Lies in Stufe 1 **ausschließlich** `blind_packet.md`! Lies `reveal_key.json`
> auf **keinen Fall** vor Abschluss von Stufe 1.

1. Lies `<out_dir>/blind_packet.md` mit `read_file`.
2. Bewerte Kandidat A und Kandidat B unabhängig anhand dieser festen Kriterien
   (Skala 1–5):
   - **Korrektheit & Fakten/Code-Qualität** (Bugs, Logikfehler, Halluzinationen)
   - **Vollständigkeit & Edge-Cases** (wurde alles Relevante bedacht?)
   - **Regelkonformität** (z. B. `AGENTS.md`/Vorgaben aus dem Prompt)
   - **Struktur & Umsetzbarkeit** (Klarheit, direkter Nutzen, kein unnötiger Ballast)
3. Arbeite **nur relevante substanzielle Unterschiede** heraus (kein
   Stil-Nitpicking).
4. Lege dich blind fest: **Sieger (A / B / Gleichstand)** und wie groß der
   Qualitätsabstand praktisch ist (vernachlässigbar / spürbar / entscheidend).
5. Speichere dieses blinde Urteil in `<out_dir>/blind_verdict.md` via `write_file`.

---

## 5. Stufe 2 — Entblindung & „Lohnt sich das bessere Modell?“

Erst **nachdem** `blind_verdict.md` geschrieben wurde:

1. Lies `<out_dir>/reveal_key.json` mit `read_file`.
2. Ordne Kandidat A und Kandidat B den echten Modellen zu – **ohne** das
   blinde Urteil aus Stufe 1 nachträglich umzudeuten!
3. Präsentiere dem Nutzer eine kompakte deutsche Auswertung:
   - **Kurzes Ampel-Urteil:**
     - `✅ Besseres Modell lohnt sich klar`
     - `🟡 Geringer Mehrwert – günstigeres Modell reicht meist`
     - `🟢 Gleichwertig (oder günstigeres besser) – günstiges Modell bevorzugen`
   - **Relevante Unterschiede (aus Stufe 1):** Konkret mit Bezug auf die nun
     entblindeten Modelle.
   - **Kennzahlen-Tabelle:** Modell, Konversations-Link (`[Modell](conversation://<id>)`),
     Input-/Cache-/Output-Tokens, Laufzeit (s), Planner-Turns, Tool-Aufrufe, Fehler.
   - **Aufgaben-Fazit:** Klare Einordnung für diese Art von Aufgabe (Qualitätsgewinn
     vs. Token-/Quota-Aufwand).
