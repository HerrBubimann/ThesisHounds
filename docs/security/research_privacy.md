# Vertraulichkeitsgrenze bei Quellen und GROBID

Diese Datei bündelt den Recherche-Datenfluss und die Vertraulichkeitsgrenze.
Das lokale Quellenverfahren beschreibt [Citation Verification](../research/citation_verification.md).

Literaturverzeichnis und DOI-Kombinationen gehören zum Schutzbereich der Arbeit.
Es existiert kein Weg von einer Analyse zu Crossref/OpenAlex/Semantic Scholar/
DataCite/Unpaywall/arXiv/Retraction Watch über HTTP. Der ResearchGateway lehnt
auch scheinbar PUBLIC deklarierte Suchanfragen ab. Keine Browserbestätigung hebt dies auf.

Der lokale Cache enthält ausschließlich unabhängig geprüfte öffentliche Snapshots.
Rohimporthash, Reviewerkennung, Zeitpunkt und Provenienz werden erhalten; Inhalte
werden weder in allgemeine Logs noch in CI-Berichte geschrieben. Nicht gefundene
Quellen und datenschutzbedingt nicht prüfbare Quellen begründen keinen automatischen
Notenabzug. Interne Quellen werden ohne öffentliche Auffindbarkeitsforderung behandelt.

GROBID bleibt opt-in und für private Daten blockiert. Header-/Citation-/Funder-
Konsolidierung ist im Adapter aus, externe Dienste sind in vorbereiteter Konfiguration
entfernt beziehungsweise auf toten Loopback gerichtet. Ein separates internes Netz
verhindert eine beabsichtigte Internetroute. Die tatsächliche GROBID-Prozess-/Host-
Abnahme ist noch offen; ein Schema-/Mocktest ist kein entsprechender Egressbeleg.

Tests: `test_academic_privacy`, `test_research_gateway`, `test_network_isolation`,
`test_source_quality` und Snapshot-Tampertests. Reale Hochschularbeiten bleiben gesperrt.

## Getrennte öffentliche Bereitstellung

Öffentliche Quelle ≠ öffentliche Fragestellung. DOI-Listen, Zitationsmuster,
Forschungsfragen und Suchbegriffe aus einer vertraulichen Arbeit behalten deren
Schutzklasse, auch nach Kürzung/Anonymisierung. Eine UI-Bestätigung erlaubt keinen
externen Transfer dieser Ableitungen.

Der PRIVATE-Prozess hat ausschließlich lokale Teilbestände:

```mermaid
flowchart LR
  subgraph Public[Getrennte öffentliche Bereitstellung - keine Thesisrechte]
    P[Öffentliche Metadaten / Hochschulunterlagen] --> R[Menschliche Herkunfts- und Rechteprüfung]
  end
  R --> I[Begrenzter Offlineimport mit SHA-256]
  subgraph Private[Private Verarbeitungsgrenze - derzeit DEVELOPMENT]
    I --> C[Öffentlicher read-only Metadatencache]
    I --> K[Regelkandidaten / getrennte Freigabeprüfung]
    D[Zugelassene PUBLIC-Fixture oder registrierter öffentlicher Pilot] --> V[Lokale Zitations- und Formalprüfung]
    C --> V
    K --> V
    V --> E[Embargo bis unabhängige Erstbewertung abgeschlossen]
    E --> H[Menschliche Prüfentscheidung]
    H --> F[Freigegebener Entwurf]
  end
```

Keine Rückkante von V/H/F zur öffentlichen Bereitstellung. ResearchGateway besitzt
keinen HTTP-Client und lehnt jede externe Suche ab, auch selbstdeklarierte PUBLIC-
Suchanfragen. `LocalResearchCache.search` sucht nur in bereits importierten Titeln.
Der optionale Quellenqualitätsreview nutzt ausschließlich den vorhandenen lokalen
Gateway mit IFC, Rollen-/Modellfreigabe, Budgets und fehlendem externen Fallback.

Private Hochschulrichtlinien und das gegebenenfalls interne Palleduhn-Original dürfen
nicht im Git-/CI-/Dockerbestand landen. Ihr Import bleibt in DEVELOPMENT gesperrt.
Ein künftig erlaubter interner Bestand benötigt Hochschulidentität, gesonderte
Speicherrechte, Parserabnahme und Weitergabe der höchsten Schutzklasse in RAG/Embeddings.
Diese Infrastruktur ist noch nicht freigegeben. Öffentliche Snapshots sind kuratierte
Literaturbestände, keine Suchprotokolle aus vertraulichen Analysen.

Keine allgemeine Logausgabe enthält extrahierte Literatur, Prompts, Quelldateinamen
oder Gutachten. Import-CLIs geben nur Status/Zähler/Hash aus und unterdrücken rohe
Validierungs-/Parserfehler. Offlinebestände werden nicht automatisch aktualisiert;
Prüfzeitpunkt und unvollständige Rücknahmeabdeckung bleiben sichtbar.
