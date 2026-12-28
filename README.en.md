# Intuis Énergie for Home Assistant

[Documentation en français](README.md) · [Beta 1](https://github.com/TraXXX86/ha-intuis-energy/releases/tag/v0.1.0b1) · [MIT license](LICENSE)

Track electricity use per Intuis Connect room, including peak and off-peak energy. This community integration reads the Intuis cloud API. It leaves heater control to your existing thermostats. No Node-RED installation is required.

## Requirements

- Home Assistant 2026.12.2 or newer. The beta was tested with 2026.12.2.
- A home with one NMG gateway and named rooms. The integration targets dual-rate energy measurements. Other tariffs and multi-gateway homes are unverified.
- An Intuis Connect account and an authorized OAuth client ID and secret. An account alone is insufficient. No client credentials are bundled.

## Installation

[Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=TraXXX86&repository=ha-intuis-energy&category=integration) or open **HACS → ⋮ → Custom repositories**. Add `https://github.com/TraXXX86/ha-intuis-energy` as an **Integration**. Find **Intuis Énergie**, download `v0.1.0b1` and restart Home Assistant. Show beta versions if needed.

If the pre-release is unavailable in the picker, download [intuis-energy-0.1.0b1.zip](https://github.com/TraXXX86/ha-intuis-energy/releases/download/v0.1.0b1/intuis-energy-0.1.0b1.zip) and extract it into your Home Assistant configuration directory. Check for `/config/custom_components/intuis_energy/manifest.json` and restart.

## Configuration

1. Open **Settings → Devices & services → Add integration → Intuis Énergie**.
2. Enter the Intuis email, account password, OAuth client ID and OAuth client secret. The last three fields are masked. Home Assistant stores all four values locally. Protect your configuration and backups, and keep credentials out of support requests.
3. Select a home. Leave **Import hourly statistics into Recorder** off until you have compared the sensor values with the Intuis application.
4. To update the credentials, open **⋮ → Reconfigure** on the entry. Re-enter all four values. They must provide access to the same home. Failed authentication preserves the previous settings.

### Sensors and Energy dashboard

Each room provides a provisional daily energy sensor in kWh and a latest measurement timestamp. All heaters in the same room share one measurement. The timestamp marks the middle of the hour. The `derniere_lecture` attribute records when the service was polled. An explicitly reported zero counts. Missing readings stay unknown.

Open **Configure** to set a polling interval of 15 to 360 minutes (default 15) and enable optional hourly import. Recorder is required for this feature. Choose the `intuis_energy:energy_` statistics under **Individual devices** in the Energy dashboard after the first successful import. The timestamp sensor exposes each statistic ID. Select one series per room and exclude overlapping daily sensors or previous imports.

The integration uses the read-only `read_muller` scope and one grouped request for both tariffs. The server may publish several hours together and revise earlier values. The last interval is held until a later sample is available and the hour has ended at least 15 minutes ago. UTC hour keys preserve local clock changes. The integration revisits today and the two previous local days, rebuilds affected cumulative values and verifies them in Recorder. Older corrections can require manual recovery. During a long outage, an additional request can recover up to seven days per cycle.

Disabling import stops future writes and retains existing statistics. To uninstall, remove the entry, uninstall the component in HACS or remove its directory, then restart Home Assistant.

## Development

Use Python 3.13 or newer with `aiohttp` and Docker for the isolated integration test.

```sh
python3 -B tests/test_logic.py
bash tests/run_ha.sh
python3 -B package.py
```

The Home Assistant test runs offline with a temporary SQLite database, simulated API responses and generated hourly readings. It verifies the credential forms, options, reauthentication, gaps, replays and corrected Energy dashboard totals. Packaging uses an explicit list of component files.

Please use [Issues](https://github.com/TraXXX86/ha-intuis-energy/issues) with reproduction steps, versions and redacted logs. This independent beta relies on an application API that may change.
