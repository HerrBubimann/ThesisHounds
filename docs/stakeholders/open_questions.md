# Offene Entscheidungen und Freigaben

Stand: 13.12.2026. Gemeinsame Liste für fachliche, organisatorische, rechtliche und
technische Entscheidungen. **Keine der hier genannten Freigaben wurde erteilt.**
Rollen sind vorgeschlagene Zuständigkeiten; eine UI-Bestätigung ersetzt keinen
institutionellen Beschluss und keine Rechtsprüfung.

| Entscheidung / benötigter Nachweis | Zuständigkeit zur Bestätigung | Verhalten bis zur Klärung |
|---|---|---|
| Autoritativer DHBW-Gutachtenbogen 2020/2023, PA1/PA2/BA-Niveaus und Kriterienfassung | Prüfungsamt, Studiengang, Fachgutachter | 126-Fragen-Katalog und institutionelle Profile bleiben Entwürfe |
| Gewichte, Quellen-/Umfangsregeln, Schwellen, K.o.-Definitionen und MENSCH-Scope, insbesondere Eigenständigkeit | Fach-/Regelverantwortliche | Keine automatische Aggregation, KI-Note oder Eigenständigkeitsfeststellung |
| Geltende StuPrO/Übergangsregel für DS23/24/25 und WI-/Palleduhn-Original | Prüfungsamt, Studiengang, Dokumentinhaber | Keine Gleichsetzung mit anderen Standorten oder öffentlich ähnlich benannten Formularen |
| Jahrgangsgebundene Format-/Seitenzählungs-/Abstract-/Zitiervorgaben und widersprüchliche Quellenstände | Studiengang, Fakultät, Fachgutachter | Konflikte sichtbar, keine normative automatische Auswahl |
| Freigabe der ML-/Interviewprofile und der neun weiteren Methodenentwürfe | Benannte Methodikexperten | Alle Profile DRAFT; keine universellen Mindeststichproben |
| Umgang mit Teilresultaten, Freeze-Korrekturen, Gutachtenformat und Widersprüchen | Prüfungsverantwortliche | Teilfreigabe deaktiviert, ursprüngliche Snapshots unveränderlich |
| Verantwortlicher, Verarbeitungszweck, Rechtsgrundlage, Informations-/Betroffenenrechte und Prüfungsprozess | Hochschule, Datenschutz, Rechtsstelle | Private Verarbeitung und Produktion bleiben gesperrt |
| KI-rechtliche Einordnung und Erforderlichkeit einer DSFA | Verantwortlicher, Rechtsstelle, Datenschutz | Keine rechtliche Einstufung oder Ausnahme durch die Software |
| Unternehmensautorisierung, NDA/Sperrvermerk, Personenkreis und Zugriffs-/Prüfrechte | Hochschule, Partnerunternehmen, Datenschutz | Fehlender Sperrvermerk oder Pseudonymisierung gilt nicht als Erlaubnis |
| SSO, Gutachterzuweisung, Mandanten, Ausnahmezugriff und Administratorrollen | Hochschul-IT, Identitätsbetrieb, Prüfungsamt | Gemeinsame Demo-Identität ist keine produktive Anmeldung |
| Inferenz-/Parserhost, DNS/TLS/Netze, GPU/RAM/Quoten, Kontext-/Cacheisolation | Hochschul-IT, Informationssicherheit | Keine Freigabe aus Mock-/Schema-/Composeprüfungen ableiten |
| Verschlüsselung, Schlüsselverwaltung, vollständige Fall-/ACL-/Release-Recovery | Hochschul-IT, Informationssicherheit | Runtime bleibt flüchtig; SQLite-Dateitests sind keine Gutachtenakte |
| Archiv-/Löschfristen, Logs, Backups, Restore und Vorfallkontakte | Prüfungsamt, Archiv, Datenschutz, IT | Technische TTL ist keine institutionelle Aufbewahrungsregel |
| Modelllizenzen, Herausgeber/Revision, Artefakthashes und reale Sicherheits-/Qualitätsmessung | Modellverantwortliche, IT, Fachgutachter | Lokale Piloten nur mit jeweils vorhandenen Belegen |
| Schicht 1: Antwortzuordnung W1 (7 oder 5 Werte), Unterprüfungen oder neue Fragen für Palleduhn W2, Methode 4.3-E2 W3, Layoutdaten W6, Feldnamen W8, Preset-Wahl E3, Quelle der Palleduhn-Kapitelverweise, Freigabe negativer Antworten und Schwellen (OF-14) | Fachverantwortliche, Studiengang, P1/P4 | Defaults und Grenzen stehen in [Entscheidungen M0](../entscheidungen_und_offene_fragen.md) und [DHBW-Katalog und Schicht 1](../dhbw_und_katalog.md); Executor aus, nie `NOT_FULFILLED`, keine Punkte |
| Referenzkurator, Metadaten-/Abstract-/Volltextrechte, Gültigkeit und Prüftermine | Bibliothek/Kurator, Fachgutachter, Datenschutz | Keine erfundenen Quellen und keine externe Recherche aus privaten Arbeiten |
| Zulässige externe Metadatenabfragen und getrennte interne Wissensbestände | Dateninhaber, Datenschutz, IT | Egress default deny; höchste Schutzklasse bleibt erhalten |
| Referenzarbeiten, unabhängige Expertenlabels, Studiendesign/Power, Bias und Akzeptanzgrenzen | Evaluation, Fachgutachter, Ethik/Datenschutz | Keine wissenschaftliche Freigabe oder bestätigte Zeitersparnis |
| Optionaler Panel-/Multimodal-/Cloudbedarf | Fachverantwortliche, IT, Datenschutz | Nicht aktiviert; Nutzen und zusätzliche Grenzen zuerst belegen |

## IDs und Beschlussnachweis

OF-01 bis OF-14 des [Katalogentwurfs](../../Prüffragen/thesishounds_kriterienkatalog.yaml)
bleiben offen. Die historischen CT-01, CT-03, CT-04 und CT-06 sind Konzeptreferenzen,
keine bestätigten Beschlüsse. Vollständige Herkunft im lokalen Inventar
`reports/open-identifiers-2.0.json`.

Jede Entscheidung benötigt Datum, benannte Autorität, genaue Quelle/Version,
Geltungsbereich und dokumentierte Einwände. Freigabebelege bleiben getrennt von
importierten Kandidaten. Technische Umsetzung wird erst nach Code-/Testnachweis
als implementiert geführt; fachliche Freigabe ist davon unabhängig.

## P1-LAYOUT-01: Layout-Extraktion

Lokales Arbeitsticket vom 17.12.2026. Vorgeschlagene Zuständigkeit: P1;
Übernahme und Termin offen. Ziel: verlässliche, dokumenthashgebundene Layoutdaten
für 4.1-K3, 4.1-E1/E2 und 4.2-K2 sowie Abzüge von Abbildungen/Tabellen beim Textteil.

Abnahmekriterien: Originalseiten/Offsets und PDF-Geometrie nachvollziehbar zuordnen,
gedruckte Seitenzahlen von PDF-Indizes trennen, Schriften/Ränder/Objektflächen mit
Unsicherheit liefern, Extraktionsverluste ausdrücklich markieren. Synthetische
Positiv-, Abweichungs- und Ausfallfälle sowie ACL-/Freigaberegressionen gehören dazu.
Keine menschlichen Eingaben in den unabhängigen Zweig, keine Inhaltslogs und keine
neue Persistenz. Bis zur Abnahme bleibt der S1-Umfang brutto und Layoutfragen bleiben
NOT_VERIFIABLE. 4.1-E2 benötigt außerdem freigegebene `formatvorgaben`.

[Produktionsvoraussetzungen](../security/production_readiness.md) ·
[Rechtliche Arbeitsgrundlage](../security/legal_requirements.md) ·
[DHBW-Quellen](../dhbw/mosbach_sources.md).
