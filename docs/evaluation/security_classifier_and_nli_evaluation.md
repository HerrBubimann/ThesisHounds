# Evaluation lokaler NLI- und Security-Classifier-Kandidaten

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Versuchs-/Messgrenze: Die unten genannten Studienbedingungen und Zahlen behalten ihren jeweiligen Erhebungszeitpunkt. Neue Kriterien-/Formularregressionen sind Softwaretests und keine reale Inferenz- oder Expertenstudie.
<!-- /documentation-review -->

Stand: 2026-12-02. Quelle sind die jeweiligen Hugging-Face-Modellkarten, am selben Tag gelesen.
Revision, Artefakt-Digest, Latenz und Erkennungsqualität im Projektkontext sind **nicht erhoben**.
Keines der Modelle ist heruntergeladen, freigegeben oder aktiv. Es gelten die bestehenden Artefakt-
und Betriebsfreigaben (kein Download ohne Hash, keine externen Inference APIs).

| Kandidat | Zweck | Lizenz laut Karte | Zugang | Sprachen | Kontext | Bemerkung |
| --- | --- | --- | --- | --- | --- | --- |
| MoritzLaurer/mDeBERTa-v3-base-mnli-xnli | NLI | In der gelesenen Modellkarte nicht genannt; vor Freigabe in den Repository-Metadaten prüfen | offen | 100 Sprachen vortrainiert, XNLI-Test deutsch 0,825, englisch 0,883 | 512 Tokens (DeBERTa-v3-Standard, nicht aus der Karte belegt) | Beispielcode der Karte nutzt `truncation=True`; ThesisHounds kürzt nie. Kein FP16. Trainiert auf MNLI/XNLI, nicht auf wissenschaftlichen Texten: fachliche Eignung ungeprüft |
| meta-llama/Llama-Prompt-Guard-2-22M | Prompt-Injection/Jailbreak | Llama 4 Community License | gated (Antrag mit Namen und Organisation) | Evaluiert u. a. Englisch, Deutsch; die Karte nennt Mehrsprachigkeit nur für 86M | 512 Tokens, Karte empfiehlt Segmentierung | Labels benign/malicious. Basis DeBERTa-xsmall. Attribution "Built with Llama" bei Weitergabe; Lizenz durch Hochschule prüfen |
| meta-llama/Llama-Prompt-Guard-2-86M | wie oben | Llama 4 Community License | gated | multilingual (mDeBERTa-Basis), Deutsch evaluiert | 512 Tokens | Karte: 97,5 % Recall bei 1 % FPR (Englisch, privater Benchmark von Meta, nicht reproduziert) |
| protectai/deberta-v3-base-prompt-injection-v2 | Prompt Injection | Apache 2.0 | offen | nur Englisch laut Karte | Karte nennt keine Grenze | Projekt laut Karte archiviert. Erkennt keine Jailbreaks und keine nicht-englischen Prompts. Für Deutsch ungeeignet |

Karten-Kennzahlen sind Herstellerangaben und keine Messung in ThesisHounds.

## Vor einer Aktivierung erforderlich

1. Hochschulfreigabe der Lizenz (insbesondere Llama 4 Community License).
2. Pin auf Commit-Revision, SHA-256 aller Dateien (`verify_artifact_manifest`), Offline-Betrieb.
3. Messung auf getrennten Validierungsdaten (synthetische deutsche und englische wissenschaftliche
   Dokumente, legitime Texte über Prompt Injection) und Festlegung der Schwelle.
   `TransformersInjectionClassifier` verlangt den Schwellenwert explizit.
4. Ressourcenmessung (CPU/GPU, Latenz je Fenster) im Zielsystem.
5. Eintrag in die Modellregistrierung; Classifier erhalten weder Tools noch Rechte.

## Methode des Vergleichs (noch nicht ausgeführt)

Gleiche Fenster, gleiche Dokumente, Precision/Recall/FPR/FNR je Sprache, Laufzeit, Speicher. Ergebnisse
werden mit Modellrevision und Datensatzversion berichtet. Bis dahin: keine Messergebnisse.
