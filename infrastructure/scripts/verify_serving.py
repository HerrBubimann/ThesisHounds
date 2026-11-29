"""Read-only integrity check of a pre-provisioned serving snapshot; never downloads."""

import argparse
import json
from pathlib import Path

from app.llm.artifacts import verify_snapshot
from app.llm.model_registry import ModelRegistry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", type=Path, required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        model = ModelRegistry.load(args.config_dir / "models.yaml").models[args.model_id]
        artifact = (
            model.magnitude_artifact if model.provider == "magnitude" else model.serving_artifact
        )
        if artifact is None:
            raise ValueError("SERVING_MANIFEST_REQUIRED")
        files = verify_snapshot(args.artifact_dir, artifact)
        print(
            json.dumps(
                {
                    "status": "LOCAL_FILES_VERIFIED_NOT_DEPLOYMENT_APPROVAL",
                    "manifest_digest": artifact.sha256
                    if model.provider == "magnitude"
                    else artifact.digest,
                    "files": len(files),
                    "bytes": sum(v[0] for v in files.values()),
                }
            )
        )
        return 0
    except (OSError, ValueError, KeyError):
        print("SERVING_ARTIFACT_VERIFICATION_FAILED")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
