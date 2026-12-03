"""Recheck saved JSON paths against authors' original matrices, without solving."""
import argparse
import hashlib
import json
from pathlib import Path
from solve import ROOT, load_data, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "results/quick")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "reference/source_manifest.json").read_text())
    for entry in manifest["files"]:
        path = ROOT / entry["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Source changed: {path}")
    count = 0
    for path in sorted(args.folder.glob("*.json")):
        result = json.loads(path.read_text())
        if "scenario" not in result:
            continue
        if result["status"] != "FEASIBLE_HEURISTIC":
            raise ValueError(f"No solution: {path.name}")
        checks, _ = audit(load_data(result["scenario"],result["profile"]),result)
        if not checks["passed"]:
            raise ValueError(f"{path.name}: {checks['errors']}")
        count += 1
        print(f"PASS {path.name}: {checks['requests_checked']} requests, {checks['students_checked']} students")
    if count == 0:
        raise ValueError("No result files found")
    print(f"Verified {count} results and {len(manifest['files'])} source hashes")


if __name__ == "__main__":
    main()
