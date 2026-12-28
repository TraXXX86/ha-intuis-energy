"""Configure Intuis from the Home Assistant UI."""

import json
from pathlib import Path

import voluptuous as vol
from homeassistant import config_entries, data_entry_flow
from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ApiError, IntuisClient, LoginError
from .const import DOMAIN, ENABLE_STATS, INTERVAL, POLL_MINUTES
from .model import InvalidData

EMAIL = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
)
SECRET = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)
OAUTH = ("client_id", "client_secret")
ACCOUNT = ("username", "password")
UPLOAD = selector.FileSelector(selector.FileSelectorConfig(accept=".json"))


def login_schema(initial):
    advanced = {vol.Optional(key): SECRET for key in OAUTH}
    if initial:
        advanced[vol.Optional("credentials_file")] = UPLOAD
    # A first-time import may supply the account as well as the OAuth pair.
    field = vol.Optional if initial else vol.Required
    return vol.Schema(
        {
            field("username"): EMAIL,
            field("password"): SECRET,
            vol.Optional("advanced"): data_entry_flow.section(
                vol.Schema(advanced), {"collapsed": True}
            ),
        }
    )


def read_credentials(path: Path, *, local=False):
    """Only accept a small JSON object with complete pairs of credentials."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(16385)
    except FileNotFoundError:
        if local:
            return {}
        raise
    if len(raw) > 16384:
        raise ValueError
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or set(data) not in (set(OAUTH), set(OAUTH + ACCOUNT))
        or (local and set(data) != set(OAUTH))
    ):
        raise ValueError
    if not all(isinstance(v, str) and v.strip() for v in data.values()):
        raise ValueError
    return data


def import_credentials(hass, upload_id):
    """The Home Assistant upload context removes the file even on failure."""
    with process_uploaded_file(hass, upload_id) as path:
        return read_credentials(path)


def validated_pair(data, keys):
    pair = {
        k: data.get(k, "") if k == "password" else data.get(k, "").strip() for k in keys
    }
    if not any(pair.values()):
        return {}
    if not all(pair.values()):
        raise ValueError
    return pair


class IntuisFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Discover the home without storing credentials until successful login."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._auth("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        """Change credentials without recreating the home or its statistics."""
        return await self._auth("reconfigure", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._auth("reauth_confirm", user_input)

    async def _credentials_from_form(self, entry, data):
        advanced = data.get("advanced", {})
        upload = advanced.get("credentials_file")
        imported = {}
        if upload:
            imported = await self.hass.async_add_executor_job(
                import_credentials, self.hass, upload
            )
        account = validated_pair(data, ACCOUNT)
        oauth = validated_pair(advanced, OAUTH)
        if imported and (oauth or (account and "username" in imported)):
            raise ValueError
        if not oauth and not imported:
            if entry is not None:
                oauth = validated_pair(entry.data, OAUTH)
            else:
                path = Path(self.hass.config.path("intuis_energy.local.json"))
                oauth = await self.hass.async_add_executor_job(
                    lambda: read_credentials(path, local=True)
                )
        merged = imported | account | oauth
        return validated_pair(merged, ACCOUNT) | validated_pair(merged, OAUTH)

    async def _auth(self, step, user_input):
        errors = {}
        entry = None
        if step == "reconfigure":
            entry = self._get_reconfigure_entry()
        elif step == "reauth_confirm":
            entry = self._get_reauth_entry()
        schema = login_schema(entry is None)
        if user_input is not None:
            try:
                user_input = await self._credentials_from_form(entry, user_input)
            except (OSError, ValueError, RecursionError):
                return self.async_show_form(
                    step_id=step, data_schema=schema, errors={"base": "invalid_input"}
                )
            if len(user_input) != 4:
                return self.async_show_form(
                    step_id=step,
                    data_schema=schema,
                    errors={
                        "base": "missing_fields"
                        if "client_id" in user_input or "username" not in user_input
                        else "missing_oauth"
                    },
                )
            client = IntuisClient(async_get_clientsession(self.hass), user_input)
            try:
                self._homes = await client.homes()
            except LoginError:
                errors["base"] = "invalid_auth"
            except (ApiError, InvalidData):
                errors["base"] = "cannot_connect"
            else:
                if not self._homes:
                    errors["base"] = "no_home"
                elif entry is not None:
                    if entry.data["home_id"] in self._homes:
                        return self.async_update_reload_and_abort(
                            entry,
                            data_updates=user_input,
                            reason=(
                                "reconfigure_successful"
                                if step == "reconfigure"
                                else "reauth_successful"
                            ),
                        )
                    errors["base"] = "wrong_home"
                else:
                    self._credentials = user_input
                    return await self.async_step_home()
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)

    async def async_step_home(self, user_input=None):
        if user_input is not None:
            home = self._homes[user_input["home_id"]]
            await self.async_set_unique_id(home.key)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=home.name,
                data={**self._credentials, "home_id": home.key},
                options={
                    INTERVAL: POLL_MINUTES,
                    ENABLE_STATS: user_input[ENABLE_STATS],
                },
            )
        labels = {h.key: f"{h.name} ({len(h.rooms)})" for h in self._homes.values()}
        return self.async_show_form(
            step_id="home",
            data_schema=vol.Schema(
                {
                    vol.Required("home_id", default=next(iter(labels))): vol.In(labels),
                    vol.Required(ENABLE_STATS, default=False): bool,
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return IntuisOptions()


class IntuisOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        INTERVAL, default=options.get(INTERVAL, POLL_MINUTES)
                    ): vol.All(vol.Coerce(int), vol.Range(min=15, max=360)),
                    vol.Required(
                        ENABLE_STATS, default=options.get(ENABLE_STATS, False)
                    ): bool,
                }
            ),
        )
