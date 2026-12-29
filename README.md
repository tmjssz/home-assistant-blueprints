# Tim's Home Assistant Blueprints

This is a collection of Home Assistant Blueprints I created.

See the [changelog](CHANGELOG.md) for the changes in each version.

| Device                                                                                 | Version   | Links                                                                                          | Install                                                                                                                                                                                                                                                                                                                                                                             |
| -------------------------------------------------------------------------------------- | --------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [🔘 Scene Cycle Button (Philips Hue)](automations/scene-cycle-hue-button.yaml)         | 2026.12.3 | [Hue Smart Button](https://www.philips-hue.com/en-us/p/hue-smart-button/046677553715#overview) | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Fscene-cycle-hue-button.yaml)          |
| [🕒 Time-based Scene Trigger Sensor](automations/time-based-scene-trigger-sensor.yaml) | 2026.12.0 |                                                                                                | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Ftime-based-scene-trigger-sensor.yaml) |

## Development

Every pull request runs the [CI workflow](.github/workflows/ci.yaml):

- **Tests**: runs the blueprints in a real Home Assistant with fake lights and a fake Hue button (`tests/`). Every Monday it also runs with the newest stable and beta release of Home Assistant.
- **Versions, README and changelog**: `scripts/check_blueprints.py` checks the metadata, inputs, links and import buttons. A blueprint that works differently needs a new version (`year.month.number`) in its description, in the table above and in the [changelog](CHANGELOG.md). Changes to texts and comments don't. If a change breaks existing automations, e.g. because it removes an input, mark it with `**Breaking**` in the changelog.
- **Formatting, spelling and workflows**: Prettier, CSpell and actionlint. Add unknown words to `cspell.yaml`.

[Another workflow](.github/workflows/pr-title.yaml) checks that the title of the pull request looks like `fix: turn on the last active scene`.

To run the tests and checks locally (Python 3.14):

```bash
pip install -r requirements-test.txt
python -m pytest -n auto
python scripts/check_blueprints.py --base origin/main
npx prettier@3.10.3 --write .
```
