"""Write the notes for the next release to a file and print its tag (r1, r2, ...).

A release covers all versions since the one before, with their text from the
changelog. Prints nothing if no blueprint has a new version since then.
"""

import re
import sys
from pathlib import Path

from check_blueprints import changelog_section, git, load, version_key, version_of

REPO = "https://github.com/tmjssz/home-assistant-blueprints"


def new_versions(changelog, name, released, current):
    """The changelog entries after the released version up to the current one."""
    if not released:
        return changelog_section(changelog, name)[:1]
    return [
        (version, text)
        for version, text in changelog_section(changelog, name)
        if re.fullmatch(r"[\d.]+", version)
        and version_key(released) < version_key(version) <= version_key(current)
    ]


def release_notes(blueprints, changelog, last_tag, tag):
    """Notes for [(name, released version or None, current version)], or None if nothing is new."""
    versions, details = [], []
    for name, released, current in blueprints:
        if released and version_key(released) >= version_key(current):
            continue
        versions.append(f"- {name}: `{current}`")
        details.append(f"## {name}")
        for version, text in new_versions(changelog, name, released, current):
            details.append(f"### {version}\n\n{text.strip()}")
    if not versions:
        return None
    link = f"compare/{last_tag}...{tag}" if last_tag else f"commits/{tag}"
    return "\n\n".join(
        ["## New Versions\n\n" + "\n".join(versions), *details, f"**Full Changelog**: {REPO}/{link}"]
    )


def main():
    tags = [tag for tag in git("tag", "--list", "r*").split() if re.fullmatch(r"r\d+", tag)]
    last_tag = max(tags, key=lambda tag: int(tag[1:]), default=None)
    tag = f"r{int(last_tag[1:]) + 1 if last_tag else 1}"
    old_paths = (
        git("ls-tree", "-r", "--name-only", last_tag, "automations/").splitlines() if last_tag else []
    )

    blueprints = []
    for path in sorted(Path("automations").glob("*.yaml")):
        blueprint = load(path.read_text(encoding="utf-8"))
        released = None
        if path.as_posix() in old_paths:
            released = version_of(load(git("show", f"{last_tag}:{path.as_posix()}")))
        blueprints.append((blueprint["blueprint"]["name"], released, version_of(blueprint)))

    changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
    if notes := release_notes(blueprints, changelog, last_tag, tag):
        Path(sys.argv[1]).write_text(notes + "\n", encoding="utf-8")
        print(tag)


if __name__ == "__main__":
    main()
