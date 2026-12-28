"""Read-only validation shared by planning and private upgrade closeout."""
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "build-tex/scripts"))
import research_state
import workspace
import inventory_tex
from build_tex import target_paths
import inspect_workspace as inspect


def baseline(root, human):
    current = research_state.snapshot(human)
    for name in ("AGENTS.md", "memory/checkpoint.md"):
        if research_state.recorded(workspace.below(root, name)) != current:
            raise ValueError(f"Baseline mismatch in {name}")
    return current


def profile(text, before, after, old, new, policy=None):
    fields = {row.split("|")[1].strip(): row.split("|")[2].strip()
              for row in text.splitlines() if row.startswith("|") and row.count("|") >= 3}
    for key in inspect.field_names(after.decode()) - inspect.field_names(before.decode()):
        if key == "Local baseline update rule" and key not in fields:
            row = next(row for row in after.decode().splitlines() if row.startswith("| " + key + " |"))
            if policy == "confirm":
                row = "| Local baseline update rule | Confirm changes with the researcher before adoption. | Preserved workspace startup rule |"
            text = re.sub(r"(?im)^\|\s*Workflow source.*$", lambda m: m[0] + "\n" + row, text, count=1)
            continue
        if fields.get(key, "").lower() in ("", "pending", "tbd", "unknown"):
            raise ValueError(f"Required project field needs an answer: {key}")
    pin = inspect.pin(text)
    if not pin or not old.startswith(pin) or "{{" in text:
        raise ValueError("Resolve the profile pin and outstanding fields")
    return re.sub(r"(?im)^(\|\s*Workflow source[^|]*\|[^|\n]*?)"+re.escape("`"+pin+"`"),
                  lambda m: m[1] + "`" + new + "`", text, count=1)


def validate(root, cfg, profile_text, template, accepted, pending):
    workspace.validate_config(root, cfg)
    issues = inspect.configuration_issues(template, cfg)
    if issues:
        raise ValueError("; ".join(issues))
    repo = root / "research"
    targets = target_paths(repo, json.dumps(cfg))
    roles = re.search(r"^## TeX targets\s*$([\s\S]*?)(?=^## |\Z)", profile_text, re.M)
    for name, (source, pdf) in targets.items():
        if not source.is_file() or pdf.is_dir():
            raise ValueError(f"Invalid registered target: {name}")
        if not roles or not re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", roles[1]):
            raise ValueError(f"Missing PROJECT.md role for registered target {name}")
    inventory_tex.inventory(repo, accepted, pending, private_targets=targets)


if __name__ == "__main__":
    sys.exit("Closeout is mandatory in upgrade.py apply and verify. Regenerate legacy plans.")
