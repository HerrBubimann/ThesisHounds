"""The fixed local workflow must work without the vulnerable legacy dependency tree."""

import os
import re
import subprocess
import sys

from tests.fixtures import ROOT


def test_locked_application_dependencies_exclude_orjson_and_unused_graph_sdk():
    prohibited = {"orjson", "langgraph", "langgraph-sdk", "langsmith", "langchain-core"}
    for path in [
        "backend/requirements.lock",
        "frontend/requirements.lock",
        "requirements-dev.lock",
    ]:
        names = set(re.findall(r"^([a-z0-9_-]+)==", (ROOT / path).read_text("utf-8"), re.M))
        assert not names & prohibited


def test_application_import_and_startup_do_not_load_legacy_json_or_telemetry_dependencies(tmp_path):
    source = """
import importlib.abc
import sys
class DenyLegacy(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'orjson', 'langgraph', 'langgraph_sdk', 'langsmith'}:
            # Simulate the clean lock installation; optional ImportError probes may fall back.
            raise ModuleNotFoundError('Legacy dependency unavailable', name=fullname)
sys.meta_path.insert(0, DenyLegacy())
from app.main import create_app
from app.config import Settings
from fastapi.testclient import TestClient
with TestClient(create_app(Settings(_env_file=None, document_store_dir=sys.argv[1]))) as client:
    assert client.get('/health').is_success
assert not {'orjson', 'langgraph', 'langgraph_sdk', 'langsmith'} & sys.modules.keys()
print('stdlib-json-local-workflow-startup-ok')
"""
    result = subprocess.run(
        [sys.executable, "-c", source, str(tmp_path)],
        env={**os.environ, "PYTHONPATH": str(ROOT / "backend")},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "stdlib-json-local-workflow-startup-ok" in result.stdout
