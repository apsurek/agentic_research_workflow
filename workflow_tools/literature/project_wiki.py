"""Refresh this workspace's project literature vault from the shared mapper registers."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=Path.cwd(),
                        help="Agent research checkout (default: current directory)")
    parser.add_argument("--mapper-checkout", type=Path,
                        help="Use this literature_mapper source checkout instead of the installed module")
    args = parser.parse_args()
    research = args.research.resolve()
    try:
        profile = json.loads((research / "PROJECT.json").read_text())
        location = profile.get("literature", {}).get("shared_root")
        if not isinstance(location, str) or not location.strip():
            parser.error("Set literature.shared_root in the research checkout's PROJECT.json")
        shared = (research / Path(location).expanduser()).resolve(strict=True)
        wiki = research.parent / "wiki"
        if wiki.is_symlink() or wiki.resolve() == shared or shared in wiki.resolve().parents or wiki.resolve() in shared.parents:
            parser.error("The sibling project wiki must be separate from the shared library")
        if not (research / ".git").exists() or research.name != "research":
            parser.error("Select the workspace's research/ Git checkout with --research")
        if args.mapper_checkout:
            mapper = args.mapper_checkout.resolve(strict=True)
            if not (mapper / "litmap/wiki.py").is_file():
                parser.error("The mapper checkout must include litmap/wiki.py")
        else:
            mapper = None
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
