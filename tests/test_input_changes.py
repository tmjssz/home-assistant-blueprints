"""The comment on pull requests describes changed inputs correctly."""

import pytest
from input_changes import BREAKS, CHECK, OK, compare_inputs, describe


def blueprint(inputs, action="light.turn_on"):
    return {"blueprint": {"name": "Lamp", "input": inputs}, "action": [{"action": action}]}


def select(*options):
    return {"selector": {"select": {"options": list(options)}}}


@pytest.mark.parametrize(
    ("old", "new", "change", "impact"),
    [
        ({"a": {}}, {}, "Removed", BREAKS),
        ({}, {"a": {}}, "New, required", BREAKS),
        ({}, {"a": {"default": 5}}, "New, default `5`", OK),
        ({"a": {"default": 5}}, {"a": {}}, "Now required", BREAKS),
        ({"a": {}}, {"a": {"default": None}}, "Now optional, default `null`", OK),
        ({"a": {"default": 5}}, {"a": {"default": 6}}, "Default `5` → `6`", CHECK),
        ({"a": {"default": "x|y"}}, {"a": {"default": ""}}, 'Default `"x\\|y"` → `""`', CHECK),
        ({"a": select("x", "y")}, {"a": select("y")}, 'Removed options: `"x"`', BREAKS),
        (
            {"a": select("x")},
            {"a": select("x", {"label": "Y", "value": "y"})},
            'New options: `"y"`',
            OK,
        ),
        (
            {"a": {"selector": {"entity": {"multiple": True}}}},
            {"a": {"selector": {"entity": None}}},
            "Selector changed",
            CHECK,
        ),
        # Inputs in a section count like all others.
        ({"s": {"name": "Section", "input": {"a": {}}}}, {}, "Removed", BREAKS),
    ],
)
def test_compares_inputs(old, new, change, impact):
    found = [found[:3] for found in compare_inputs(blueprint(old), blueprint(new))]
    assert found == [("a", change, impact)]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ({"a": {"name": "A", "description": "x"}}, {"a": {"name": "B", "description": "y"}}),
        ({"a": {}}, {"s": {"name": "Section", "input": {"a": {}}}}),
        ({"a": select({"label": "X", "value": "x"})}, {"a": select({"label": "Y", "value": "x"})}),
    ],
)
def test_ignores_texts_and_sections(old, new):
    assert list(compare_inputs(blueprint(old), blueprint(new))) == []


TEXT = """\
blueprint:
  name: Lamp
  description: "**Version**: {version}"
  input:
    lamp:
{default}action: {action}
"""
OLD = TEXT.format(version="2026.12.1", default="", action="[]")


def test_describes_the_worst_impact_first():
    text = describe(
        TEXT.format(version="2026.12.1", default="      default: 1\n", action="[]"),
        TEXT.format(version="2026.12.2", default="", action="[]"),
    )
    assert text.startswith("### Lamp `2026.12.1` → `2026.12.2`\n\n⚠️ **Some existing automations")
    assert "| `lamp` | Now required | ⚠️ Don't load if it isn't set |" in text
    assert "Triggers and actions are unchanged." in text


def test_mentions_changed_logic_without_input_changes():
    text = describe(OLD, OLD.replace("[]", "[{stop: x}]"))
    assert "### Lamp `2026.12.1`\n\n✅ No input changes." in text
    assert "variables changed too" in text
