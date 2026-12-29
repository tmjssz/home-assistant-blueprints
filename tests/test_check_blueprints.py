"""The checks in scripts/check_blueprints.py find what they should."""

import pytest
from check_blueprints import GITHUB, IMPORT, check_blueprint, check_change, quote

PATH = "automations/lamp.yaml"
BLUEPRINT = f"""\
blueprint:
  name: Lamp
  description: |
    Turns on a lamp.

    **Version**: 2026.12.1
  domain: automation
  author: Someone
  source_url: {GITHUB}{PATH}
  input:
    lamp:
      name: Lamp
      description: The lamp.
      selector:
        entity:
    extras:
      name: Extras
      input:
        level:
          name: Level
          description: The brightness.
          default: 5
          selector:
            number:
trigger: []
action:
  - action: light.turn_on
    target:
      entity_id: !input lamp
    data:
      brightness: !input level
"""
README = f"| [Lamp]({PATH}) | 2026.12.1 | [Install]({IMPORT}{quote(GITHUB + PATH, safe='')}) |"
CHANGELOG = "# Changelog\n\n## Lamp\n\n### 2026.12.1\n\n- New.\n\n### 2026.12.0\n\n- First.\n"
NEXT = ("2026.12.1", "2026.12.2")
NEXT_CHANGELOG = CHANGELOG.replace("### 2026.12.1", "### 2026.12.2\n\n- More.\n\n### 2026.12.1")


def test_consistent_blueprint():
    assert list(check_blueprint(PATH, BLUEPRINT, README, CHANGELOG)) == []


@pytest.mark.parametrize(
    ("blueprint", "readme", "changelog", "problem"),
    [
        ((f"{PATH}\n", "automations/other.yaml\n"), None, None, "source_url has to be"),
        (("  author: Someone\n", ""), None, None, "author is missing"),
        (("!input level", "7"), None, None, "input level is never used"),
        (("!input level", "!input levle"), None, None, "input levle is used but not defined"),
        (("      description: The lamp.\n", ""), None, None, "input lamp has no description"),
        (("2026.12.1", "1.0"), None, None, "needs a version like"),
        (None, ("2026.12.1", "2026.12.0"), None, "README doesn't show version"),
        (None, ("lamp.yaml)", "light.yaml)"), None, "not listed in the README"),
        (None, ("%2Flamp.yaml", "%2Flight.yaml"), None, "import button"),
        (None, None, ("## Lamp", "## Lamps"), "changelog has no section"),
        (None, None, ("### 2026.12.1", "### 2026.12.2"), "newest version in the changelog"),
    ],
)
def test_finds_inconsistencies(blueprint, readme, changelog, problem):
    texts = [
        text.replace(*change) if change else text
        for text, change in ((BLUEPRINT, blueprint), (README, readme), (CHANGELOG, changelog))
    ]
    assert any(problem in found for found in check_blueprint(PATH, *texts))


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ([], None),
        ([("The lamp.", "Your lamp.")], None),
        ([("name: Level", "name: Brightness")], None),
        ([("light.turn_on", "light.toggle")], "still has version 2026.12.1"),
        ([("default: 5", "default: 6")], "still has version 2026.12.1"),
        ([("light.turn_on", "light.toggle"), NEXT], None),
        ([("2026.12.1", "2026.11.9")], "version went down"),
        ([("2026.12.1", "2026.12.10")], None),
        ([("          default: 5\n", ""), NEXT], "input level no longer has a default"),
        ([("    lamp:\n", "    light:\n"), NEXT], "input lamp was removed, new input light has no default"),
    ],
)
def test_compares_with_the_previous_version(changes, problem):
    new = BLUEPRINT
    for change in changes:
        assert change[0] in new
        new = new.replace(*change)
    found = list(check_change(BLUEPRINT, new, NEXT_CHANGELOG))
    assert found == [] if problem is None else any(problem in text for text in found)


def test_removed_option_is_breaking():
    old = BLUEPRINT.replace("number:", "select:\n              options: [low, {label: High, value: high}]")
    new = old.replace("[low, {label: High, value: high}]", "[low]").replace(*NEXT)
    assert "no longer has the option high" in "".join(check_change(old, new, NEXT_CHANGELOG))


def test_breaking_change_is_fine_when_the_changelog_says_so():
    new = BLUEPRINT.replace("          default: 5\n", "").replace(*NEXT)
    changelog = NEXT_CHANGELOG.replace("- More.", "- **Breaking**: choose a level.")
    assert list(check_change(BLUEPRINT, new, changelog)) == []
