"""Describe how the inputs of the blueprints changed since a Git revision, as Markdown.

For the comment on pull requests: which inputs changed, and what that means for
automations that already use the blueprint. Prints nothing if no blueprint changed.
"""

import json
import sys
from pathlib import Path

from check_blueprints import flat_inputs, git, load, options, same_logic, version_of, without_texts

OK, CHECK, BREAKS = range(3)
ICONS = {OK: "✅", CHECK: "🔶", BREAKS: "⚠️"}
VERDICTS = {
    OK: "The input changes don't affect existing automations.",
    CHECK: "The input changes may affect existing automations.",
    BREAKS: "Some existing automations need changes.",
}


def code(value):
    text = json.dumps(value, ensure_ascii=False)
    text = text if len(text) <= 60 else text[:59] + "…"
    return f"`{text}`".replace("|", "\\|")


def compare_inputs(old, new):
    """Yield (input, change, impact, effect on existing automations)."""
    before = flat_inputs(old["blueprint"].get("input"))
    after = flat_inputs(new["blueprint"].get("input"))

    for name in before:
        if name not in after:
            yield name, "Removed", BREAKS, "A value set for it is ignored"

    for name, now in after.items():
        if name not in before:
            if "default" in now:
                yield name, f"New, default {code(now['default'])}", OK, "Use the default"
            else:
                yield name, "New, required", BREAKS, "Don't load until it's set"
            continue

        was = before[name]
        if "default" in was and "default" not in now:
            yield name, "Now required", BREAKS, "Don't load if it isn't set"
        elif "default" not in was and "default" in now:
            yield name, f"Now optional, default {code(now['default'])}", OK, "Keep their value"
        elif was.get("default") != now.get("default"):
            change = f"Default {code(was['default'])} → {code(now['default'])}"
            yield name, change, CHECK, "Change if it isn't set"

        removed = [option for option in options(was) if option not in options(now)]
        added = [option for option in options(now) if option not in options(was)]
        if removed:
            change = f"Removed options: {', '.join(map(code, removed))}"
            yield name, change, BREAKS, "Need another option if they use a removed one"
        if added and options(was):
            yield name, f"New options: {', '.join(map(code, added))}", OK, "Keep their value"
        if not (removed or added) and without_texts(was.get("selector")) != without_texts(
            now.get("selector")
        ):
            yield name, "Selector changed", CHECK, "Check that their value still fits"


def describe(old_text, new_text):
    """Markdown for one changed blueprint."""
    old, new = load(old_text), load(new_text)
    before, after = version_of(old), version_of(new)
    version = f"`{after}`" if before == after else f"`{before}` → `{after}`"
    lines = [f"### {new['blueprint']['name']} {version}", ""]

    changes = list(compare_inputs(old, new))
    if changes:
        impact = max(change[2] for change in changes)
        lines += [
            f"{ICONS[impact]} **{VERDICTS[impact]}**",
            "",
            "| Input | Change | Existing automations |",
            "| --- | --- | --- |",
        ]
        lines += [
            f"| `{name}` | {change} | {ICONS[impact]} {effect} |"
            for name, change, impact, effect in changes
        ]
    else:
        lines.append(f"{ICONS[OK]} No input changes.")
    lines.append("")
    if same_logic(old, new):
        lines.append("Triggers and actions are unchanged.")
    else:
        lines.append(
            "Triggers, actions or variables changed too. This only compares inputs, "
            "so see the changelog for what works differently."
        )
    return "\n".join(lines)


def main():
    base = git("merge-base", sys.argv[1], "HEAD").strip()
    old_paths = git("ls-tree", "-r", "--name-only", base, "automations/").splitlines()
    new_paths = [path.as_posix() for path in Path("automations").glob("*.yaml")]
    parts = []
    for path in sorted({*old_paths, *new_paths}):
        if path not in new_paths:
            parts.append(f"### `{path}`\n\n⚠️ **Removed or renamed.** Its import link stops working.")
            continue
        new = Path(path).read_text(encoding="utf-8")
        if path not in old_paths:
            meta = load(new)["blueprint"]
            count = len(flat_inputs(meta.get("input")))
            parts.append(f"### {meta['name']}\n\n🆕 New blueprint with {count} inputs.")
        elif (old := git("show", f"{base}:{path}")) != new:
            parts.append(describe(old, new))
    if parts:
        print("## Blueprint changes\n\n" + "\n\n".join(parts))


if __name__ == "__main__":
    main()
