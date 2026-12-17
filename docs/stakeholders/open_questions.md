# Offene Entscheidungen und Freigaben

Stand: 15.12.2026. Gemeinsame Liste für fachliche, organisatorische, rechtliche und
technische Entscheidungen. **Keine der hier genannten Freigaben wurde erteilt.**
Rollen sind vorgeschlagene Zuständigkeiten; eine UI-Bestätigung ersetzt keinen
institutionellen Beschluss und keine Rechtsprüfung.

| Entscheidung / benötigter Nachweis | Zuständigkeit zur Bestätigung | Verhalten bis zur Klärung |
|---|---|---|
| Kursbezeichnungsschema auf DHBW-Mosbach-Deckblättern (Annahme: Buchstabenende DS/WI plus zweistellige Jahreszahl) und Zuordnung Studiengang/Jahrgang/Arbeitstyp → Bewertungsprofil | Studiengangsleitung, Prüfungsamt | Kurscode allein nur `MEDIUM` und manuelle Auswahl; ohne freigegebenes Profil kein Profilvorschlag |
| Autoritativer DHBW-Gutachtenbogen 2020/2023, PA1/PA2/BA-Niveaus und Kriterienfassung | Prüfungsamt, Studiengang, Fachgutachter | 126-Fragen-Katalog und institutionelle Profile bleiben Entwürfe |
| Gewichte, Quellen-/Umfangsregeln, Schwellen, K.o.-Definitionen und MENSCH-Scope, insbesondere Eigenständigkeit | Fach-/Regelverantwortliche | Keine automatische Aggregation, KI-Note oder Eigenständigkeitsfeststellung |
| Geltende StuPrO/Übergangsregel für DS23/24/25 und WI-/Palleduhn-Original | Prüfungsamt, Studiengang, Dokumentinhaber | Keine Gleichsetzung mit anderen Standorten oder öffentlich ähnlich benannten Formularen |
| Jahrgangsgebundene Format-/Seitenzählungs-/Abstract-/Zitiervorgaben und widersprüchliche Quellenstände | Studiengang, Fakultät, Fachgutachter | Konflikte sichtbar, keine normative automatische Auswahl |
| Freigabeverfahren für importierte Bewertungskataloge (Entwurf → Profil), inklusive Umgang mit Kriterien über dem Sechs-Kriterien-Profillimit | Studiengang, Fach-/Regelverantwortliche | Importierte Kataloge bleiben fallbezogene `DRAFT`-Referenz ohne Wirkung auf Profil, Bewertung und KI |
| Freigabe der ML-/Interviewprofile und der neun weiteren Methodenentwürfe | Benannte Methodikexperten | Alle Profile DRAFT; keine universellen Mindeststichproben |
| Umgang mit Teilresultaten, Freeze-Korrekturen, Gutachtenformat und Widersprüchen | Prüfungsverantwortliche | Teilfreigabe deaktiviert, ursprüngliche Snapshots unveränderlich |
| OCR-/Layoutverfahren und fachlicher Umgang mit unvollständigen PDF-Extraktionen | Prüfungsverantwortliche, Informationssicherheit, Datenschutz | Uploadvorschau zeigt Lücken; keine OCR und keine Übernahme unvollständiger Dokumente |
| Verantwortlicher, Verarbeitungszweck, Rechtsgrundlage, Informations-/Betroffenenrechte und Prüfungsprozess | Hochschule, Datenschutz, Rechtsstelle | Private Verarbeitung und Produktion bleiben gesperrt |
| KI-rechtliche Einordnung und Erforderlichkeit einer DSFA | Verantwortlicher, Rechtsstelle, Datenschutz | Keine rechtliche Einstufung oder Ausnahme durch die Software |
| Unternehmensautorisierung, NDA/Sperrvermerk, Personenkreis und Zugriffs-/Prüfrechte | Hochschule, Partnerunternehmen, Datenschutz | Fehlender Sperrvermerk oder Pseudonymisierung gilt nicht als Erlaubnis |
| SSO, Gutachterzuweisung, Mandanten, Ausnahmezugriff und Administratorrollen | Hochschul-IT, Identitätsbetrieb, Prüfungsamt | Gemeinsame Demo-Identität ist keine produktive Anmeldung |
| Inferenz-/Parserhost, DNS/TLS/Netze, GPU/RAM/Quoten, Kontext-/Cacheisolation | Hochschul-IT, Informationssicherheit | Keine Freigabe aus Mock-/Schema-/Composeprüfungen ableiten |
| Verschlüsselung, Schlüsselverwaltung, vollständige Fall-/ACL-/Release-Recovery | Hochschul-IT, Informationssicherheit | Runtime bleibt flüchtig; SQLite-Dateitests sind keine Gutachtenakte |
| Archiv-/Löschfristen, Logs, Backups, Restore und Vorfallkontakte | Prüfungsamt, Archiv, Datenschutz, IT | Technische TTL ist keine institutionelle Aufbewahrungsregel |
| Modelllizenzen, Herausgeber/Revision, Artefakthashes und reale Sicherheits-/Qualitätsmessung | Modellverantwortliche, IT, Fachgutachter | Lokale Piloten nur mit jeweils vorhandenen Belegen |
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

[Produktionsvoraussetzungen](../security/production_readiness.md) ·
[Rechtliche Arbeitsgrundlage](../security/legal_requirements.md) ·
[DHBW-Quellen](../dhbw/mosbach_sources.md).
