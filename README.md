# Model Duell (`/model_duell`)

Ein lokales Antigravity-Plugin für einen **streng getrennten, blinden A/B-Modellvergleich** mit anschließender Kosten-/Nutzen-Einschätzung durch ein starkes Judge-Modell.

## Funktionen

- **Post-hoc-Vergleich (`prepare`):** Vergleicht zwei bereits durchgeführte Konversationen anhand ihrer lokalen Transkripte (`transcript.jsonl` / `transcript_full.jsonl`).
- **Optionaler Verzeichnis-Diff (`--dir1`, `--dir2`):** Vergleicht Datei-Ergebnisse zweier getrennter Zielverzeichnisse direkt als anonymisierten Unified-Diff (ohne `git worktree`).
- **Direktstart (`dispatch`):** Startet eine Aufgabe optional getrennt auf zwei **explizit gewählten** Modellen über `ConversationService/CreateConversation`.
- **2-Stufen-Blind-Judge:**
  1. **Stufe 1 (strikt blind):** Bewertung anhand `blind_packet.md` (zufälliges A/B-Los, zensierte Modellnamen/IDs/Pfade) → schreibt `blind_verdict.md`.
  2. **Stufe 2 (Entblindung):** Erst danach Auswertung von `reveal_key.json` (Modellzuordnung, Tokens, Laufzeit, Tool-Fehler, Konversations-Links und klares „Lohnt sich?“-Urteil).

## Konfiguration

- **Vergleichsmodelle:** Es gibt bewusst **keine Standardmodelle**. Fehlende oder identische Angaben erzeugen eine klare Fehlermeldung.
- **Judge-Modell:** Konfigurierbar über die Konstante `DEFAULT_JUDGE_MODEL` ganz oben in `scripts/model_duell.py` (Standard: `"gemini-4-neon-high"`, per `--judge-model` überschreibbar).

## Aufrufbeispiele im Chat

Post-hoc-Vergleich zweier Konversationen:
```text
/model_duell Vergleiche @[conversation:Erste] und @[conversation:Zweite]
```

Mit zwei unterschiedlichen Ausgabe-Verzeichnissen:
```text
/model_duell Vergleiche @[conversation:Erste] (Ordner D:\test\run1) mit @[conversation:Zweite] (Ordner D:\test\run2)
```

Direktstart auf zwei explizit gewählten Modellen:
```text
/model_duell Starte mit gemini-4-hydrogen-medium vs gemini-4-neon-high: Erstelle einen Parser für ...
```
