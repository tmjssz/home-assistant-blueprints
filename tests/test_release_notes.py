"""The release notes cover all versions since the last release."""

from release_notes import release_notes

CHANGELOG = """\
# Changelog

## Lamp

### 2026.12.10

- Third.

### 2026.12.9

- Second.

### 2025.1.0

- First.

### Initial version (2024-07-21)

- Older.

## Fan

### 2026.1.0

- New.
"""


def test_all_versions_since_the_last_release():
    notes = release_notes(
        [("Lamp", "2025.1.0", "2026.12.10"), ("Fan", "2026.1.0", "2026.1.0")], CHANGELOG, "r3", "r4"
    )
    assert notes.startswith("## New Versions\n\n- Lamp: `2026.12.10`\n\n## Lamp\n\n### 2026.12.10")
    assert "- Second." in notes
    assert "- First." not in notes
    assert "Older" not in notes
    assert "Fan" not in notes
    assert notes.endswith("/compare/r3...r4")


def test_new_blueprint_with_its_newest_version():
    notes = release_notes([("Lamp", None, "2026.12.10")], CHANGELOG, "r3", "r4")
    assert "- Third." in notes
    assert "- Second." not in notes


def test_nothing_new():
    assert release_notes([("Fan", "2026.1.0", "2026.1.0")], CHANGELOG, "r3", "r4") is None
