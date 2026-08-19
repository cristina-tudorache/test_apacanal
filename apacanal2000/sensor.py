"""Senzori pentru Apa Canal 2000."""
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ApaCanalDataUpdateCoordinator

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Adăugare senzori pe baza intrării de configurare."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    coordinator: ApaCanalDataUpdateCoordinator = entry_data["coordinator"]

    async_add_entities(
        [
            ApaCanalBalanceSensor(coordinator, entry),
            ApaCanalLatestInvoiceSensor(coordinator, entry),
        ]
    )

class ApaCanalBaseEntity(CoordinatorEntity[ApaCanalDataUpdateCoordinator]):
    """Entitate de bază Apa Canal."""

    def __init__(self, coordinator: ApaCanalDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"Apa Canal 2000 ({coordinator.data['client_info'].client_code})",
            "manufacturer": "Apa Canal 2000",
            "model": "Cont Client",
        }

class ApaCanalBalanceSensor(ApaCanalBaseEntity, SensorEntity):
    """Senzor Sold Total."""

    _attr_name = "Sold Apa Canal"
    _attr_native_unit_of_measurement = "RON"
    _attr_device_class = SensorDeviceClass.MONETARY

    def __init__(self, coordinator: ApaCanalDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_sold"

    @property
    def native_value(self) -> float:
        return self.coordinator.data["client_info"].balance

    @property
    def extra_state_attributes(self) -> dict:
        info = self.coordinator.data["client_info"]
        return {
            "client_code": info.client_code,
            "client_name": info.name,
            "id_client": info.id_client,
        }

class ApaCanalLatestInvoiceSensor(ApaCanalBaseEntity, SensorEntity):
    """Senzor Valoare Ultimă Factură."""

    _attr_name = "Ultima Factura Apa Canal"
    _attr_native_unit_of_measurement = "RON"
    _attr_device_class = SensorDeviceClass.MONETARY

    def __init__(self, coordinator: ApaCanalDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_ultima_factura"

    @property
    def native_value(self) -> float | None:
        invoice = self.coordinator.data["latest_invoice"]
        return invoice.value if invoice else None

    @property
    def extra_state_attributes(self) -> dict:
        invoice = self.coordinator.data["latest_invoice"]
        if not invoice:
            return {}
        return {
            "number": invoice.number,
            "issue_date": str(invoice.issue_date),
            "due_date": str(invoice.due_date),
            "remaining": invoice.remaining,
            "invoice_id": invoice.invoice_id,
        }