"""Refresh this workspace's project literature vault from the shared mapper registers."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workspace import Workspace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=Path.cwd(),
                        help="Agent research checkout (default: current directory)")
    parser.add_argument("--mapper-checkout", type=Path,
                        help="Use this literature_mapper source checkout instead of the installed module")
    parser.add_argument("--shared-root", type=Path, help="Register the canonical literature folder")
    parser.add_argument("--configure", action="store_true", help="Save locations and exit before building")
    args = parser.parse_args()
    research = args.research.resolve()
    try:
        ws = Workspace.open(research.parent, repo=research)
        profile = ws.config
        settings = profile.setdefault("literature", {})
        location = str(args.shared_root) if args.shared_root else settings.get("shared_root")
        if not isinstance(location, str) or not location.strip():
            parser.error("Set literature.shared_root in the workspace PROJECT.json")
        shared = (research / Path(location).expanduser()).resolve(strict=True)
        wiki = research.parent / "wiki"
        if wiki.is_symlink() or wiki.resolve() == shared or shared in wiki.resolve().parents or wiki.resolve() in shared.parents:
            parser.error("The sibling project wiki must be separate from the shared library")
        if not (research / ".git").exists() or research.name != "research":
            parser.error("Select the workspace's research/ Git checkout with --research")
        if not shared.is_dir():
            parser.error("The shared library root must be a directory")
        checkout = args.mapper_checkout or settings.get("mapper_checkout")
        if checkout:
            mapper = (research / Path(checkout).expanduser()).resolve(strict=True)
            if not (mapper / "litmap/wiki.py").is_file():
                parser.error("The mapper checkout must include litmap/wiki.py")
        else:
            mapper = None
        csv_location = "../wiki/literature_relevance.csv"
        if settings.get("relevance_csv", csv_location) != csv_location:
            parser.error(f"The mapper uses {csv_location}; reconcile the configured CSV before building")
        settings.update(shared_root=str(shared), relevance_csv=csv_location)
        if mapper:
            settings["mapper_checkout"] = str(mapper)
        profile_path = ws.profiles["PROJECT.json"]
        if profile != json.loads(profile_path.read_text()):
            with tempfile.NamedTemporaryFile("w", dir=ws.root, delete=False) as temp:
                json.dump(profile, temp, ensure_ascii=False, indent=2)
                temp.write("\n")
            Path(temp.name).replace(profile_path)
        if args.configure:
            return 0
        for filename in ("sources.json", "edges.json", "stub_papers.json", "unmatched_refs.csv"):
            if not (shared / "literature_extracts" / filename).is_file():
                parser.error(f"Shared library is missing {filename}. Build it with literature_mapper first.")
        cmd = [sys.executable]
        if mapper is None:
            cmd.append("-I")
        cmd.extend(["-m", "litmap.wiki", str(shared), "--project-wiki", str(wiki)])
        return subprocess.run(cmd, cwd=mapper).returncode
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Project literature wiki: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
