# Tim's Home Assistant Blueprints

This is a collection of Home Assistant Blueprints I created.

See the [changelog](CHANGELOG.md) for the changes in each version.

| Device                                                                                 | Version   | Links                                                                                                         | Install                                                                                                                                                                                                                                                                                                                                                                             |
| -------------------------------------------------------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [🔘 Scene Cycle Button (Philips Hue)](automations/scene-cycle-hue-button.yaml)         | 2026.12.5 | [Hue Smart Button](https://www.philips-hue.com/en-us/support/product/smart-button/100021), paired through ZHA | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Fscene-cycle-hue-button.yaml)          |
| [🕒 Time-based Scene Trigger Sensor](automations/time-based-scene-trigger-sensor.yaml) | 2026.12.0 |                                                                                                               | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Ftime-based-scene-trigger-sensor.yaml) |
| [🏖️ Vacation Lights](automations/vacation-lights.yaml)                                 | 2026.12.0 |                                                                                                               | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Fvacation-lights.yaml)                 |
| [🚨 Vacation Motion Alarm](automations/vacation-motion-alarm.yaml)                     | 2026.12.0 |                                                                                                               | [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ftmjssz%2Fhome-assistant-blueprints%2Fblob%2Fmain%2Fautomations%2Fvacation-motion-alarm.yaml)           |

## Development

Every pull request runs the [CI](.github/workflows/ci.yaml) and two smaller workflows:

- **Tests**: runs the blueprints in a real Home Assistant with fake lights and fake events of a Hue button (`tests/`). The tests of the vacation blueprints skip the waiting with a simulated clock (`tests/virtual_time.py`). Every Monday it also runs with the newest stable and beta release of Home Assistant.
- **Versions, README and changelog**: `scripts/check_blueprints.py` checks the metadata, inputs, links and import buttons. A blueprint that works differently needs a new version (`year.month.number`) in its description, in the table above and in the [changelog](CHANGELOG.md). Changes to texts and comments don't. If a change breaks existing automations, e.g. because it removes an input, mark it with `**Breaking**` in the changelog.
- **Formatting, spelling and workflows**: Prettier, CSpell and actionlint. Add unknown words to `cspell.yaml`.
- **[PR title](.github/workflows/pr-title.yaml)**: has to look like `fix: turn on the last active scene`.
- **[Input changes](.github/workflows/input-changes.yaml)**: if a blueprint changed, a comment lists the changed inputs and what they mean for existing automations.

Once a pull request with a new version is on `main` and the CI passed there, the next release (`r4`, `r5`, ...) is created with the texts from the changelog. The [link check](.github/workflows/links.yaml) looks for dead links every Monday.

To run the tests and checks locally (Python 3.14):

```bash
pip install -r requirements-test.txt
python -m pytest -n auto
python scripts/check_blueprints.py --base origin/main
npx prettier@3.10.3 --write .
```
