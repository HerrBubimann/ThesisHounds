## Beschreibung

<!-- Was ändert sich und warum? Bitte keine echten Arbeiten, Prompts oder personenbezogenen Daten einfügen. -->

## Zugehöriges Issue

<!-- z. B. Closes #123 -->

## Lokal ausgeführte Prüfungen

- [ ] `make ci` bzw. `python infrastructure/scripts/run_ci.py ci` erfolgreich
- [ ] Neue oder geänderte Funktionalität ist durch Tests abgedeckt
- [ ] Nur synthetische Testdaten, LLMs gemockt
- [ ] Optional: `make docker-smoke` (bei Änderungen an Dockerfiles, Compose oder Runtime)

## Datenschutz und Sicherheit

- [ ] Keine echten wissenschaftlichen Arbeiten, Prompts, Modellantworten oder personenbezogenen Daten im Code, in Tests, Logs oder Screenshots
- [ ] Keine Secrets oder Zugangsdaten
- [ ] Keine externen KI-APIs, Policies unverändert, oder Änderung unten begründet
- [ ] Datenschutzrelevante Änderung? Wenn ja, hier beschreiben:

## Dokumentation (gemäß `docs/dokumentationskonzept.md`)

- [ ] Nur die zuständigen Slots der 12 kanonischen Dateien in `docs/` aktualisiert — keine neuen `.md`/`.html`-Dateien (Ausnahme: nicht-normative Berichte unter `docs/berichte/YYYY-MM-DD_*.md`)
- [ ] `python infrastructure/scripts/check_documentation.py` bestanden
- [ ] SOLL (`docs/gesamtkonzept.md`), IST (`docs/status_und_validierung.md`), echte Prüfnachweise und offene Freigaben sauber getrennt ausgewiesen
- [ ] Mocktests, reale Inferenz und Fachfreigaben getrennt ausgewiesen

## Breaking Changes

- [ ] Keine
- [ ] Ja, und zwar (API-Vertrag, Konfiguration, Compose, Datenformat):

## Bekannte Einschränkungen

<!-- Was ist bewusst nicht enthalten oder noch offen? -->
