# Privacy architecture

Erneutes Security-Folgeaudit: [Validierungsstand](../validation.md).
Frontend-IP-Pinning, eigenständige Bereitstellungszone, volle Modellmanifest-Digests,
Bibliografie-IFC und Request-/Antwortlimits ergänzen die nachstehenden Kontrollen.

Ergänzung 27.11.2026: Die [Mosbach-Wissensbasis](../dhbw/assessment_profiles.md)
und [lokale Quellenprüfung](research_privacy.md) erweitern ausschließlich
die öffentliche/synthetische Entwicklungsbasis. Neue Parser-/Importpfade sind kein
Realdokumenteingang. Interne Kataloge und private GROBID-Aufrufe bleiben gesperrt.
Keine private Runtime-Netzwerkroute zu Rechercheprovidern wurde geöffnet. Der separate
öffentliche Sync ist ausschließlich für feste unabhängig geprüfte Metadatensätze vorgesehen.

Implementierungsabgleich: 28.11.2026. Einstieg: [Gap Analysis und Plan](production_readiness.md),
[Produktionssperren](production_readiness.md), [Validierungsstand](../validation.md).

## Verbindliche Grenze

Wissenschaftliche Arbeiten und alle Ableitungen verlassen niemals die autorisierte
Verarbeitungsumgebung. Benutzer, LLMs und Agenten können diese Regel nicht aufheben.
Öffentliche Herkunft muss unabhängig feststehen; Anonymisierung ist keine Freigabe.
Auch INTERNAL darf nicht extern verarbeitet werden. In diesem Repository bleibt
zusätzlich jede öffentliche externe Modellverarbeitung deaktiviert.

## Implementierter Zustand

- `Settings.security_mode`: nur DEVELOPMENT startet. UNIVERSITY_SECURE,
  PUBLIC_RESEARCH und EXPERIMENTAL_PUBLIC werden serverseitig abgelehnt.
- Standard ist der deterministische `DemoProvider` ohne Netzwerk-/Datei-I/O.
  Er simuliert Abläufe, keine fachliche Modellleistung. Der getrennt konfigurierte
  `local_pilot` benötigt reale Artefakt-/Katalogfreigaben und registrierte PUBLIC-Daten;
  er hat keinen Mock-/Cloudfallback.
- Adressierbar sind die synthetische Fixture oder registrierte, erneut geprüfte
  öffentliche Pilot-PDFs. Keine freie/private Uploadroute, kein privater PDF-/OCR-
  oder persistenter Vektordatenbankpfad. Freier `/chat` ist gesperrt;
  ausschließlich das feste Signal `Test` ist zugelassen.
- Lokale Textchunks und Feature-Hash-Vektoren bleiben im analyse-/dokumentbezogenen
  Reviewkontext. Kein externer Embedder oder globaler Index. Feedback/Provenance
  unterliegen ACL, Erstbewertungs-/Ergebnisembargo, höchster Klasse und Parent-TTL.
  Keine automatische Trainingsnutzung oder Feedbackaggregation.
- `Classification`: PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED; unbekannt/fehlend
  ergibt RESTRICTED. SYNTHETIC ist Herkunft, keine zusätzliche Schutzklasse.
- `InformationLabel` ist unveränderlich, verbindet Quellen nur innerhalb einer
  Analyse und übernimmt deren höchste Klasse. Gateway und Agentenkontexte setzen
  die Klasse serverseitig; Modellantworten können sie nicht ändern.
- `PolicyEngine` ist der obligatorische Modelladapter der `PrivacyPolicyEngine`.
  Der aktuelle Adapter erlaubt nur freigegebene PUBLIC-Demonstrationen. Die
  zusätzliche Entscheidung REQUIRE_AUTHORIZED_APPROVAL ist keine Benutzerfreigabe.
- `OllamaProvider` verlangt einen Gateway-Dispatchkontext. Externe Ziele,
  unbekannte Ports/Downloads, Redirects und manipulierte Client-Basisadressen
  werden blockiert. Der produktive App-Client verwendet IP-Pinning ohne Proxy-Umgebung.
- Agenten erben Datenklasse, Analyse, Dokument-, Modell-, Tool- und Zielmengen.
  Die Registry prüft Parentgrenzen zusätzlich zur Factory; keine Shell/Code-/Netztools.
- Objekt-ACLs prüfen Identität, Zuweisung und einzelne Berechtigungen. Rollen
  verleihen keine Inhaltsrechte. Die Demoidentität ist ausdrücklich **kein SSO**.
- Freie menschliche Kommentare/Fragen sind RESTRICTED. Ihre Weitergabe an Modelle
  bleibt gesperrt. Eine ausdrücklich bestätigte menschliche Prüfung ohne Modell
  erhält den anschließenden Begutachtungsablauf.
- Inferenz-/Create-/Delete-Audit enthält nur erlaubte technische Metadaten.
  Allgemeine HTTP-/Tracinglogs sind unterdrückt, Fehler generisch, API-Antworten no-store.
- Speicherung außerhalb des Source-Repositorys; synthetische Run-Dateien sind UUID-,
  registrierte Pilotdateien SHA-256-gebunden. TTL,
  Shutdown-Cleanup, Orphan-Sweep und explizite Delete-Endpunkte.
- Vor jedem CI-Artefaktupload werden Reports auf die synthetischen Canary-Marker
  einschließlich Base64/Hex und Chunkgrenzen geprüft. Bei Treffer oder fehlender
  Prüfbarkeit scheitert der Job und der Upload wird gesperrt.

## Vertrauensmodell und Grenzen

Benutzer-HTTP-Header, Dokumenttexte, Modellantworten und Agentenspezifikationen
begründen keine Autorität. Quellcode, Betreiberkonfiguration und Hostadministration
sind vertrauenswürdig vorausgesetzt. Python im selben Prozess ist keine Sandbox:
ein kompromittierter Host oder beliebiger Schadcode könnte Prüfungen manipulieren.
Daher bleiben Betriebssystemisolation, Default-Deny-Egress, verschlüsselte Speicher,
TLS-Serviceidentitäten, SSO und organisatorische Freigaben verpflichtend.

Die nftables-Datei ist eine **nicht installierte Vorlage**. Ein Docker-Netzwerkname,
ein grünes CI oder `deployment_type=LOCAL` beweist keine Hochschulfreigabe.
Der Hochschulstack verweigert deshalb zurzeit den Start. Ein echtes SSO, sichere
Parserprozesse, durable Mandantenspeicher und produktive Schlüsselverwaltung sind
geplant und nicht als implementiert ausgewiesen.

## Verarbeitungsübersicht für die institutionelle Prüfung

Arbeitsgrundlage zur VVT-/DSFA-Prüfung; keine bestätigte Rechtsgrundlage oder
vollständiges Verzeichnis nach Art. 30 DSGVO. Implementierungsabgleich 28.11.2026; institutionelle Prüfung weiterhin offen.

| Bestand / Zweck | Daten / Schutzklasse | Speicher / Empfänger | Löschung / offene Entscheidung |
|---|---|---|---|
| Hochschulwissen | öffentliche Regeln PUBLIC; interne Originale standardmäßig RESTRICTED | getrennte lokale Bibliothek; private Importe aktuell gesperrt | versionierte öffentliche Referenzen kontrolliert verwalten; interne Frist offen |
| Öffentliche Forschung | geprüfte Metadaten/Material PUBLIC | lokale Teilbestände, kein automatischer HTTP-Abruf | Kurator verwaltet Aktualität/Lizenzen, keine vertraulichen Suchhistorien |
| Analyse | synthetische Fixture oder registrierte, unabhängig geprüfte öffentliche Pilotdatei PUBLIC; private Arbeit RESTRICTED und gesperrt | lokale CPU/RAM/temporärer Store, In-Process-Mock | technische TTL/DELETE; keine offiziellen Prüfungsfristen behaupten |
| Erst-/Zweitbewertung | menschliche Angaben/abgeleitete Gesamtsicht RESTRICTED | zugewiesene synthetische Sitzung; kein Modellzugriff auf menschliche Erstbewertung | RAM-Record mit TTL/DELETE/Shutdown, Backupgrenzen offen |
| Formalien/Quellenbefunde | Schutzklasse der Arbeit, Bestätigungen RESTRICTED | erst nach Embargo sichtbar, lokale Prüfentscheidungen | gleicher Record-Lifecycle; öffentliches Material wird nicht zum Suchlog umgewidmet |
| Gutachten | Entwurf/Schlussentscheidung RESTRICTED | menschliche Freigabe, expliziter lokaler TXT-/Markdown-Download; kein automatischer Versand | Archivierungsbedarf/Frist durch Prüfungsamt klären |
| Sicherheitsprotokoll | technische IDs/Entscheidungen, kein Dokumenttext | lokal; keine externen Traces | Fristen, Zugriff und Integrität durch Betrieb bestätigen |
| Entwicklung/CI | Code, öffentliche Metadaten und synthetische Tests | Repository/Actions; keine echten Arbeiten | Artefaktfristen sind technische CI-Einstellungen |

Verantwortlicher, Auftragsverarbeiter, Betroffenengruppen, Rechtsgrundlage,
Informationspflichten, Rechteprozess und Datenempfänger müssen institutionell
festgelegt werden. Keine Freigabe durch bloße Bedienung der Demo.
