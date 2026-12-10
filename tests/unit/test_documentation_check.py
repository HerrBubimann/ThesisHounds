"""Documentation regressions must fail the existing code-quality gate."""

import json
import subprocess
from unittest.mock import patch

from infrastructure.scripts.check_documentation import anchors, check_documents, main


def test_links_unicode_duplicate_sections_and_code_examples(tmp_path):
    target = tmp_path / "Ziel mit Leerzeichen.md"
    target.write_text("# Überblick\n\n## Doppelt\n\n## Doppelt\n", encoding="utf-8")
    source = tmp_path / "README.md"
    source.write_text(
        "# Start\n[Ziel](<Ziel mit Leerzeichen.md#überblick>)\n"
        "[Wiederholung](Ziel%20mit%20Leerzeichen.md#doppelt-1)\n"
        "[Extern](https://example.invalid/never-fetch)\n"
        "```markdown\n[Beispiel](missing.md)\n```\n"
        "<!-- [Entwurf](missing.md) -->\n"
        "[ref]: Ziel%20mit%20Leerzeichen.md#doppelt\n",
        encoding="utf-8",
    )
    assert not check_documents(tmp_path, [source, target])["problems"]
    assert "doppelt-1" in anchors(target.read_text("utf-8"))
    source.write_text(
        "[Kaputt](missing.md)\n[Falsch](Ziel%20mit%20Leerzeichen.md#fehlt)\n"
        "[Ausbruch](../outside.md)",
        encoding="utf-8",
    )
    assert {p["reason"] for p in check_documents(tmp_path, [source])["problems"]} == {
        "MISSING_LOCAL_TARGET",
        "MISSING_SECTION_ANCHOR",
        "LINK_OUTSIDE_REPOSITORY",
    }


def test_cli_checks_git_inventory_writes_evidence_and_fails_closed(tmp_path, monkeypatch):
    source = tmp_path / "README.md"
    source.write_text("# Test\n\n[Selbst](#test)", encoding="utf-8")
    with patch(
        "infrastructure.scripts.check_documentation.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout=b"README.md\0"),
    ):
        assert main(["--root", str(tmp_path), "--output", str(tmp_path / "report.json")]) == 0
    assert json.loads((tmp_path / "report.json").read_text("utf-8"))["documents"] == 1
    monkeypatch.chdir(tmp_path)
    with patch(
        "infrastructure.scripts.check_documentation.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout=b"README.md\0"),
    ):
        assert main(["--root", "."]) == 0
    with patch(
        "infrastructure.scripts.check_documentation.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout=b""),
    ):
        assert main(["--root", "."]) == 1
    with patch(
        "infrastructure.scripts.check_documentation.subprocess.run", side_effect=FileNotFoundError
    ):
        assert main(["--root", str(tmp_path)]) == 1
    source.write_bytes(b"\xff\xff")
    assert check_documents(tmp_path, [source])["problems"][0]["reason"] == "UNREADABLE_MARKDOWN"
