"""DataUpdateCoordinator pentru Apa Canal 2000."""
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApaCanalApi
from .const import DOMAIN, DEFAULT_SCAN_INTERVAL
from .exceptions import ApiError

_LOGGER = logging.getLogger(__name__)

class ApaCanalDataUpdateCoordinator(DataUpdateCoordinator):
    """Clasă pentru gestionarea preluării datelor de la API."""

    def __init__(self, hass: HomeAssistant, api: ApaCanalApi) -> None:
        """Inițializare coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.api = api

    async def _async_update_data(self):
        """Aduce ultimele date de la Apa Canal 2000."""
        try:
            client_info = await self.api.async_get_client_details()
            invoices = await self.api.async_get_invoice_history(client_info.id_client)
            
            # Sortează facturile după data emiterii
            invoices_sorted = sorted(invoices, key=lambda x: x.issue_date, reverse=True)
            latest_invoice = invoices_sorted[0] if invoices_sorted else None

            return {
                "client_info": client_info,
                "latest_invoice": latest_invoice,
                "invoices": invoices_sorted,
            }
        except ApiError as err:
            raise UpdateFailed(f"Eroare la comunicarea cu Apa Canal 2000: {err}") from err