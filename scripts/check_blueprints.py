"""Check that the blueprints, the README and the changelog fit together.

Without arguments: metadata, version and links of every blueprint.
With --base REV also compares with REV: a blueprint that works differently needs
a higher version, and a change that breaks existing automations has to be
marked with "**Breaking**" in the changelog of that version.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import yaml

GITHUB = "https://github.com/tmjssz/home-assistant-blueprints/blob/main/"
IMPORT = "https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url="
VERSION = re.compile(r"\*\*Version\*\*: (\S+)")
CALVER = re.compile(r"20\d\d\.([1-9]|1[0-2])\.\d+")
LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)#\s]+)")
# Only shown in the UI, so changing them doesn't need a new version.
TEXTS = {"name", "description", "icon", "collapsed", "label"}


class Input(str):
    """The name of an !input."""


class Loader(yaml.SafeLoader):
    pass


Loader.add_constructor("!input", lambda loader, node: Input(loader.construct_scalar(node)))


def load(text):
    return yaml.load(text, Loader=Loader)


def used_inputs(node):
    if isinstance(node, Input):
        yield str(node)
    elif isinstance(node, dict):
        for value in node.values():
            yield from used_inputs(value)
    elif isinstance(node, list):
        for value in node:
            yield from used_inputs(value)


def flat_inputs(inputs):
    """All inputs by name, including those in sections."""
    result = {}
    for name, definition in (inputs or {}).items():
        if isinstance(definition, dict) and "input" in definition:
            result.update(flat_inputs(definition["input"]))
        else:
            result[name] = definition or {}
    return result


def options(definition):
    """The values to choose from, if the input has a select selector."""
    select = (definition.get("selector") or {}).get("select") or {}
    return [
        option["value"] if isinstance(option, dict) else option
        for option in select.get("options", [])
    ]


def version_of(blueprint):
    match = VERSION.search(blueprint["blueprint"].get("description") or "")
    return match and match[1]


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def changelog_section(changelog, name):
    """The versions of a blueprint in the changelog: [(version, text)], newest first."""
    for section in re.split(r"^## ", changelog, flags=re.M)[1:]:
        title, _, body = section.partition("\n")
        if title.strip() == name:
            entries = re.split(r"^### ", body, flags=re.M)[1:]
            return [(entry.partition("\n")[0].strip(), entry.partition("\n")[2]) for entry in entries]
    return []


def check_blueprint(path, text, readme, changelog):
    """Yield what's wrong with one blueprint. The path is relative to the repo."""
    blueprint = load(text)
    meta = blueprint["blueprint"]
    url = GITHUB + path

    if meta.get("source_url") != url:
        yield f"source_url has to be {url}"
    if not meta.get("author"):
        yield "author is missing"

    inputs = flat_inputs(meta.get("input"))
    used = set(used_inputs({key: value for key, value in blueprint.items() if key != "blueprint"}))
    for name in sorted(inputs.keys() - used):
        yield f"input {name} is never used"
    for name in sorted(used - inputs.keys()):
        yield f"input {name} is used but not defined"
    for name, definition in inputs.items():
        for field in ("name", "description", "selector"):
            if not definition.get(field):
                yield f"input {name} has no {field}"

    version = version_of(blueprint)
    if not version or not CALVER.fullmatch(version):
        yield f"the description needs a version like **Version**: 2026.12.0, found {version}"
        return

    row = next((line for line in readme.splitlines() if f"]({path})" in line), None)
    if row is None:
        yield "not listed in the README"
    else:
        if version not in [cell.strip() for cell in row.split("|")]:
            yield f"the README doesn't show version {version}"
        if IMPORT + quote(url, safe="") + ")" not in row:
            yield "the import button in the README is missing or has the wrong URL"

    versions = [entry for entry, _ in changelog_section(changelog, meta["name"])]
    if not versions:
        yield f'the changelog has no section "## {meta["name"]}"'
    elif versions[0] != version:
        yield f"the newest version in the changelog is {versions[0]}, the blueprint has {version}"


def without_texts(node, inside_inputs=False):
    """The blueprint without texts that are only shown in the UI."""
    if isinstance(node, dict):
        return {
            key: without_texts(value, key == "input")
            for key, value in node.items()
            if inside_inputs or key not in TEXTS
        }
    if isinstance(node, list):
        return [without_texts(value) for value in node]
    return node


def same_logic(old, new):
    """Whether only the metadata and inputs differ."""
    return {k: v for k, v in old.items() if k != "blueprint"} == {
        k: v for k, v in new.items() if k != "blueprint"
    }


def breaking_changes(old, new):
    """Yield why automations made with the old blueprint could stop working."""
    before = flat_inputs(old["blueprint"].get("input"))
    after = flat_inputs(new["blueprint"].get("input"))
    for name in sorted(before.keys() - after.keys()):
        yield f"input {name} was removed"
    for name in sorted(after):
        if "default" not in after[name]:
            if name not in before:
                yield f"new input {name} has no default"
            elif "default" in before[name]:
                yield f"input {name} no longer has a default"
        if name in before:
            for option in options(before[name]):
                if option not in options(after[name]):
                    yield f"input {name} no longer has the option {option}"


def check_change(old_text, new_text, changelog):
    """Yield what's missing for the change from one version of a blueprint to the next."""
    old, new = load(old_text), load(new_text)
    before, after = version_of(old), version_of(new)
    if not (before and after and CALVER.fullmatch(before) and CALVER.fullmatch(after)):
        return  # Reported by check_blueprint

    if version_key(after) < version_key(before):
        yield f"the version went down from {before} to {after}"
    if after == before and not (
        same_logic(old, new)
        and without_texts(old["blueprint"]) == without_texts(new["blueprint"])
    ):
        yield f"the blueprint changed, but still has version {before}"

    entry = dict(changelog_section(changelog, new["blueprint"]["name"])).get(after, "")
    breaking = list(breaking_changes(old, new))
    if breaking and "**Breaking**" not in entry:
        yield (
            f"breaks existing automations ({', '.join(breaking)}): "
            f'explain it in the changelog of {after}, marked with "**Breaking**"'
        )


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Git revision to compare with")
    base = parser.parse_args().base

    readme = Path("README.md").read_text(encoding="utf-8")
    changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
    paths = sorted(path.as_posix() for path in Path("automations").glob("*.yaml"))
    problems = []
    for path in paths:
        text = Path(path).read_text(encoding="utf-8")
        problems += [(path, problem) for problem in check_blueprint(path, text, readme, changelog)]

    if base:
        base = git("merge-base", base, "HEAD").strip()
        old_paths = git("ls-tree", "-r", "--name-only", base, "automations/").splitlines()
        for path in old_paths:
            if path in paths:
                text = Path(path).read_text(encoding="utf-8")
                problems += [
                    (path, problem)
                    for problem in check_change(git("show", f"{base}:{path}"), text, changelog)
                ]
            elif path.endswith(".yaml"):
                problems.append((path, "removed or renamed, which breaks its import link"))

    for document, text in (("README.md", readme), ("CHANGELOG.md", changelog)):
        problems += [
            (document, f"link to missing file {target}")
            for target in LINK.findall(text)
            if not Path(target).exists()
        ]

    for path, problem in problems:
        print(f"::error file={path}::{path}: {problem}")
    if not problems:
        print(f"{len(paths)} blueprints are consistent.")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
