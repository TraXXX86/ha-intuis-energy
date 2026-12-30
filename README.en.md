# Intuis Énergie for Home Assistant

[Documentation en français](README.md) · [Stable release 1.0.0](https://github.com/TraXXX86/ha-intuis-energy/releases/tag/v1.0.0) · [MIT license](LICENSE)

Track electricity use per Intuis Connect room, including peak and off-peak energy. This community integration reads the Intuis cloud API. It leaves heater control to your existing thermostats. No Node-RED installation is required.

## Requirements

- Home Assistant 2026.12.2 or newer. Tested with 2026.12.2.
- A home with one NMG gateway and named rooms. The integration targets dual-rate energy measurements. Other tariffs and multi-gateway homes are unverified.
- An Intuis Connect account and an authorized OAuth client ID and secret. An account alone is insufficient. No client credentials are bundled.

If you already use Node-RED, check the parameters sent to `/oauth2/token` in your own Intuis flow. The OAuth pair may appear as `ClientId` and `ClientSecret`. If you only have an account, ask [Intuis support](https://intuis.fr/aide-contact) about read access before installing. We have not found a public client registration procedure.

**Upgrading from the beta?** Update Intuis Énergie in Marketplace or HACS. Keep the existing integration entry and Energy dashboard statistics. Restart Home Assistant if prompted. Version 1.0.0 keeps the behavior and sensor identifiers of beta 2.

## 1. Install in Marketplace

1. [Open Intuis Énergie in Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TraXXX86&repository=ha-intuis-energy&category=integration). Connect GitHub if prompted and confirm the custom repository. Alternatively, go to **Settings → Marketplace → Add from link** and paste `https://github.com/TraXXX86/ha-intuis-energy`.
2. On the repository page, select the stable release and choose **Install**.
3. Continue if the setup form opens. Otherwise, restart if prompted and [open the setup form](https://my.home-assistant.io/redirect/config_flow_start/?domain=intuis_energy) or go to **Settings → Devices & services → Add integration → Intuis Énergie**.

For manual installation, download [intuis-energy-1.0.0.zip](https://github.com/TraXXX86/ha-intuis-energy/releases/download/v1.0.0/intuis-energy-1.0.0.zip) and extract it into your Home Assistant configuration directory. Check for `/config/custom_components/intuis_energy/manifest.json` and restart.

## 2. Sign in

1. Enter your Intuis email and password. On first setup, use **Advanced** to supply the OAuth ID and secret unless already configured in `/config/intuis_energy.local.json`. This optional JSON file accepts just `client_id` and `client_secret`.
2. Alternatively, import a JSON file in **Advanced**. Supply the two OAuth keys and optionally both `username` and `password`. Leave imported fields blank. Home Assistant removes the uploaded copy after reading. Delete the temporary original too.
3. Choose a home. Keep hourly statistics off until you have checked the sensors. The four values are stored in the local Home Assistant entry. Protect your configuration and backups. Never publish credentials.
4. For **⋮ → Reconfigure** or reauthentication, enter your email and password. Advanced fields can replace the saved OAuth pair. Failed login or a different home leaves the original settings in place.

Tokens are held in memory. The client uses the password at startup and when a refresh token is unavailable or rejected. A temporary service failure during renewal does not trigger a password retry.

## 3. Check your sensors

Open **Intuis Énergie** under **Settings → Devices & services**. Each room has two sensors. **Energy today** shows provisional kWh since local midnight. **Latest Intuis reading** shows the time of the last measurement. All heaters in the same room share one measurement. The timestamp marks the middle of the hour. The `derniere_lecture` attribute records when the service was polled. An explicitly reported zero counts. Missing readings stay unknown.

Compare one room with the Intuis app over the same period, including both tariffs. You can stop here if you only need the sensors.

## 4. Add rooms to the Energy dashboard

1. Select **Configure** on the integration and enable **Import hourly statistics into Recorder**. Keep the 15-minute default to start. The interval can be set from 15 to 360 minutes.
2. After the first import, go to **Energy → Edit dashboard → Electricity → Individual devices → Add device**.
3. Search for `Intuis` under device energy consumption. Select **Intuis · room name · Énergie horaire**. Leave the power field blank and save. Repeat once per room.
4. Check **Energy → Electricity**. Keep the whole-home meter under grid connections. To prevent double counting, exclude the daily sensor and any previous import for the same heaters.

If only the daily sensors appear, check Recorder and the hourly import option. Look for `dernier_debut_importe` on **Latest Intuis reading** and reload the Energy page when a date appears. The `statistique_horaire` attribute identifies the correct series.

## History and corrections

The integration uses the read-only `read_muller` scope and one grouped request for both tariffs. The server may publish several hours together and revise earlier values. The last interval is held until a later sample is available and the hour has ended at least 15 minutes ago. UTC hour keys preserve local clock changes. The integration revisits today and the two previous local days, rebuilds affected cumulative values and verifies them in Recorder. Older corrections can require manual recovery. During a long outage, an additional request can recover up to seven days per cycle.

Disabling import stops future writes and retains existing statistics. To uninstall, remove the entry, uninstall the component in Marketplace or remove its directory, then restart Home Assistant.

## Development

Use Python 3.13 or newer with `aiohttp` and Docker for the isolated integration test.

```sh
python3 -B tests/test_logic.py
bash tests/run_ha.sh
python3 -B package.py
```

The Home Assistant test runs offline with a temporary SQLite database, simulated API responses and generated hourly readings. It verifies the credential forms, options, reauthentication, gaps, replays and corrected Energy dashboard totals. Packaging uses an explicit list of component files.

Please use [Issues](https://github.com/TraXXX86/ha-intuis-energy/issues) with reproduction steps, versions and redacted logs. This community integration relies on an application API that may change.
