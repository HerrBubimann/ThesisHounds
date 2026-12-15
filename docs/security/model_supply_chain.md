# Model supply chain

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Es wurden keine Modellartefakte für diese Verbesserung heruntergeladen oder aktiviert. Modell-, Lizenz-, Kontext- und Sicherheitsfreigaben bleiben getrennte Voraussetzungen.
<!-- /documentation-review -->

Modellhersteller, Gewichtequelle, Inferenzanbieter, Betriebsort und Netzwerkziel
sind unterschiedliche Vertrauensentscheidungen. Internationale Gewichte können
lokal zulässig sein; derselbe Modellname bei einem Cloudanbieter bleibt gesperrt.
`config/models.yaml` führt die angeforderten Betriebs-/Privacyattribute. Alle
ausgelieferten Modelle haben ausschließlich DEVELOPMENT_ONLY-Status, PUBLIC als
erlaubte Klasse und **keine produktive Lizenz-/Sicherheitsfreigabe**. Die App
verwendet standardmäßig einen deterministischen Mock, keine echten Gewichte.

## Provisioning

`provision.py` verwendet seit dem Folgeaudit ausschließlich das eigenständige
Projekt `thesishounds-provisioning`. Es startet nur `model-provisioner` in einem
separaten Online-Netz, nicht den Verarbeitungsstack. Vor jeder Änderung wird ein
aktives Modell-Volume abgelehnt. Der bestehende Anwendungsstack wird nicht gestoppt.
Gemountet wird nur das ausdrücklich benannte Modell-Volume. Ein kurzlebiger,
unprivilegierter Helper prüft vollständige Digests über Loopback, ohne Dateimount.
Abschließend wird die Onlinezone auch bei Fehlern entfernt. Keine vertraulichen
Arbeiten, Kontexte oder Verarbeitungsschlüssel dürfen in dieser Zone vorhanden sein.

Vor echten Modellen: Modellsteward prüft Lizenz, Hersteller/Quelle, erlaubten
Einsatzzweck, Dateiformat, Revision/Hash, Herkunft, Schwachstellen, Fähigkeiten,
Hardware, Datenverarbeitungsort und Endpunkt. HF-Metadaten verlangen eine feste
40-stellige Revision, SHA256, GGUF/safetensors und dokumentierte Reviews, bevor
ein Kandidat aktiviert wird. Diese Metadatenvalidierung ist **keine** eigenständige
Prüfung der heruntergeladenen Bytes. Die Registry unterstützt zusätzlich `version`,
`weights_origin` und `expected_digest` für Ollama-Artefakte. Provisioning verlangt
APPROVED für Lizenz/Security/Modell und den vollen Digest; DEVELOPMENT_ONLY genügt
nicht. Router und Ollama-Adapter verweigern einen abweichenden installierten Digest
vor dem Promptversand. Ein Tag-/Dateihash ist trotzdem kein Beweis für sichere
Gewichte oder eine institutionelle Freigabe; produktive Verarbeitung bleibt gesperrt.

Ollamas [Tags-API](https://docs.ollama.com/api/tags) liefert den Manifestdigest des
Servers. Die volle Übereinstimmung verhindert unbeabsichtigte Tagwechsel; sie
beweist keine unveränderten Gewichtsdateien auf einem kompromittierten Server.
Zwischen Statusprüfung und Inferenz bleibt außerdem ein Laufzeitwechsel durch
privilegierte Operatoren möglich. Immutable Artefakte, getrennte Schreibrechte,
Single-Operator-Provisioning und Zielhostabnahme sind weiterhin erforderlich.
Die Volume-Aktivitätsprüfung ist kein verteilter Lock gegen gleichzeitigen Start
durch andere Administratoren. Fehlerhafte Downloads bleiben bis zur berechtigten
Bereinigung im Modell-Volume; sie werden durch den Digestcheck nicht freigegeben.

## Runtime

Kein `pull`/Downloadpfad im Provider, kein HF-Inferenceclient, kein Remote Code,
keine automatische Aktualisierung oder externe Fallbacks. HF/Transformers offline,
HF-Telemetrie aus; Ollama Cloud aus. Modell-/Abhängigkeitsinstallation ist kein
Agententool. Python-Abhängigkeiten und CI-Actions sind bereits hash-/SHA-gepinnt.
Operatoren müssen Basisimage-/Modellprovenienz, SBOM, Signaturen soweit vorhanden,
Schwachstellenscans und einen Widerruf kompromittierter Artefakte ergänzen.

Für neue freigegebene Revisionen: isoliert erwerben → prüfen → immutable Artefakt
und Reviewbeleg archivieren → offline importieren → gegen synthetische Daten
qualifizieren → organisatorisch genehmigen. Bei Änderung eines Digests, Hosts,
Providers oder Telemetrieverhaltens bisherige Freigabe erneut prüfen.

## Laufzeitgrenze und Provisioning

Standard in DEVELOPMENT ist der In-Process-Mock; kontrollierte PUBLIC-Piloten benötigen die vorhandenen gesonderten Freigaben. Modellhersteller und
Betriebsort sind getrennte Registryfelder. Qwen/Meta/Mistral im Modellkatalog sind
keine Cloudfreigabe und keine gemessenen Qualitätszusagen. Weitere HF-Artefakte
benötigen überprüfte Revision, Lizenz, Format, Hash und Herkunft, bevor sie enabled werden.

Der lokale Gateway erzwingt vor jedem Aufruf Provider-, Rollen-, Endpunkt-, Schutzklassen-
und Budgetprüfung. Routerauswahl, dynamische Agenten und Quellenqualitätsreview
nutzen diese Grenze. Keine externen Provider, OCR-/Embeddingdienste oder Modellfallbacks
sind registriert. Ein Ausfall endet kontrolliert; das Ausweichziel wird nicht extern.

Der Ollama-Adapter pinnt Zieladresse/IP/Port/Pfad, ignoriert Proxyumgebungen und
Redirects. Die universitäre Inferenzadresse ist **noch nicht** technisch abgenommen;
Konfiguration `LOCAL`/`UNIVERSITY` ersetzt diesen Nachweis nicht. Reale Modelldigests,
Hostkapazität und GPU-Messwerte fehlen weiterhin.

MODEL_PROVISIONING ist ein eigener benannter Sicherheitsmodus, besitzt aber keinen
Zugang zum Analyseprozess: Settings/Privacy-Engine lehnen diesen Modus dort ab.
Das eigenständige Provisioning-Projekt darf nur ohne Thesis-/Gutachtenspeicher laufen.
Keine automatischen Downloads, Remote-Code-Ausführung oder Updates während einer Bewertung.
Root-/Modellserveradministratoren bleiben eine organisatorisch abzusichernde Vertrauensgrenze.
