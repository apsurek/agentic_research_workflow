"""Refresh this workspace's project literature vault from the shared mapper registers."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workspace import Workspace, absolute, overlaps


def external_directory(ws, location):
    # Existing relative mappings remain research-relative, even after migration.
    value = str(location)
    if ":" in value and not Path(value).is_absolute():
        path = ws.external(value)
    else:
        path = absolute(ws.research / Path(value).expanduser())
    if not path.is_dir() or overlaps(path, ws.root):
        raise ValueError(f"Expected an external directory outside the workspace: {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--research", type=Path, help="Select an installed research checkout")
    parser.add_argument("--mapper-checkout", type=Path,
                        help="Use this literature_mapper source checkout instead of the installed module")
    parser.add_argument("--shared-root", type=Path, help="Register the canonical literature folder")
    parser.add_argument("--configure", action="store_true", help="Save locations and exit before building")
    args = parser.parse_args()
    try:
        ws = Workspace.open(args.workspace, start=args.research, repo=args.research)
        original = ws.profiles["PROJECT.json"].read_bytes()
        profile = ws.config
        if json.loads(original) != profile:
            raise ValueError("Project settings changed during inspection")
        settings = profile.setdefault("literature", {})
        location = str(args.shared_root) if args.shared_root else settings.get("shared_root")
        if not isinstance(location, str) or not location.strip():
            parser.error("Set literature.shared_root in the workspace PROJECT.json")
        shared = external_directory(ws, location)
        wiki = ws.wiki
        checkout = args.mapper_checkout or settings.get("mapper_checkout")
        if checkout:
            mapper = external_directory(ws, checkout)
            if not (mapper / "litmap/wiki.py").is_file():
                parser.error("The mapper checkout must include litmap/wiki.py")
        else:
            mapper = None
        csv_location = "../wiki/literature_relevance.csv"
        if settings.get("relevance_csv", csv_location) != csv_location:
            parser.error(f"The mapper uses {csv_location}; reconcile the configured CSV before building")
        settings.update(shared_root=location, relevance_csv=csv_location)
        if mapper:
            settings["mapper_checkout"] = str(checkout)
        profile_path = ws.profiles["PROJECT.json"]
        if profile != json.loads(original):
            with tempfile.NamedTemporaryFile("w", dir=ws.root, delete=False) as temp:
                path = Path(temp.name)
                try:
                    json.dump(profile, temp, ensure_ascii=False, indent=2)
                    temp.write("\n")
                    temp.close()
                    if profile_path.read_bytes() != original:
                        raise ValueError("Project settings changed during configuration")
                    path.replace(profile_path)
                finally:
                    path.unlink(missing_ok=True)
        if args.configure:
            return 0
        for filename in ("sources.json", "edges.json", "stub_papers.json", "unmatched_refs.csv"):
            if not (shared / "literature_extracts" / filename).is_file():
                parser.error(f"Shared library is missing {filename}. Build it with literature_mapper first.")
        cmd = [sys.executable, "-B"]
        if mapper is None:
            cmd.append("-I")
        cmd.extend(["-m", "litmap.wiki", str(shared), "--project-wiki", str(wiki)])
        return subprocess.run(cmd, cwd=mapper or ws.root).returncode
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Project literature wiki: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
