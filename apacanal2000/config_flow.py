"""Config flow pentru Apa Canal 2000 integration."""
import logging
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
#####from curl_cffi.requests import AsyncSession

from .api import ApaCanalApi
from .const import CONF_PASSWORD, CONF_USERNAME, DOMAIN
from .exceptions import LoginError, ApiError, SessionExpired

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

class ApaCanalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Gestionare Config Flow Apa Canal 2000."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Pasul inițial de configurare."""
        errors = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
#
        # Folosim AsyncSession din curl_cffi pentru a trece de Cloudflare
#            async with AsyncSession() as session:
            api = ApaCanalApi(
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                session,
            )
#
            try:
                await api.async_login()
            except LoginError:
                errors["base"] = "invalid_auth"
            except SessionExpired:
                _LOGGER.error("Access forbidden (403) - Cloudflare block sau sesiune expirata")
                errors["base"] = "cannot_connect"
            except ApiError as err:
                _LOGGER.error("Eroare API Apa Canal: %s", err)
                errors["base"] = "cannot_connect"
            except Exception as err:
                _LOGGER.exception("Eroare neașteptată la autentificare: %s", err)
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"Apa Canal ({user_input[CONF_USERNAME]})",
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )