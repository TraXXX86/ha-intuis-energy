"""Configure Intuis from the Home Assistant UI."""

import voluptuous as vol
from homeassistant import config_entries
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
CREDENTIALS = vol.Schema(
    {
        vol.Required("username"): EMAIL,
        vol.Required("password"): SECRET,
        vol.Required("client_id"): SECRET,
        vol.Required("client_secret"): SECRET,
    }
)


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

    async def _auth(self, step, user_input):
        errors = {}
        if user_input is not None:
            user_input = {
                k: user_input[k] if k == "password" else user_input[k].strip()
                for k in ("username", "password", "client_id", "client_secret")
            }
            if not all(user_input.values()):
                return self.async_show_form(
                    step_id=step,
                    data_schema=CREDENTIALS,
                    errors={"base": "missing_fields"},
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
                elif step in ("reconfigure", "reauth_confirm"):
                    entry = (
                        self._get_reconfigure_entry()
                        if step == "reconfigure"
                        else self._get_reauth_entry()
                    )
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
        return self.async_show_form(
            step_id=step, data_schema=CREDENTIALS, errors=errors
        )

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
