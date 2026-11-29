"""Prepare the Vercel release without copying the private checkout or Python venv."""
import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stage(target):
    target = target.resolve()
    if target == ROOT or ROOT in target.parents:
        raise ValueError("Choose a staging directory outside the project.")
    target.mkdir(parents=True, exist_ok=True)
    if any(p.name != ".vercel" for p in target.iterdir()):
        raise ValueError("Use an empty staging folder, or one containing only .vercel.")
    for folder in ["api", "public"]:
        shutil.copytree(ROOT / folder, target / folder,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in ["data/performance.sqlite", "src/web_metrics.py", "src/advisor.py", "src/freeform.py", "src/__init__.py", "LICENSE"]:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    config = {
        "framework": None,
        "functions": {"api/dashboard.py": {"includeFiles": "{data/performance.sqlite,src/**}", "maxDuration": 60}},
        "headers": [{"source": "/(.*)", "headers": [
            {"key":"X-Content-Type-Options","value":"nosniff"},
            {"key":"Referrer-Policy","value":"strict-origin-when-cross-origin"}]}],
    }
    (target/"vercel.json").write_text(json.dumps(config,indent=2), encoding="utf-8")
    (target/"pyproject.toml").write_text('[project]\nname = "fieldnote-analytics"\nversion = "1.0.0"\nrequires-python = ">=3.12,<3.13"\ndependencies = []\n', encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    stage(parser.parse_args().destination)
