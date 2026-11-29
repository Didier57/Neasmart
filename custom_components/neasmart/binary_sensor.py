"""Binary sensor platform for the Nea Smart integration."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DEVICE_FIELDS,
    HEATAREA_FIELDS,
    PLATFORM_BINARY_SENSOR,
    DeviceField,
    HeatAreaField,
    Zone,
)
from .coordinator import NeaSmartCoordinator
from .entity import (
    NeaSmartDeviceEntity,
    NeaSmartZoneEntity,
    as_int,
    zone_device_info,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensors declared by the integration."""
    coordinator: NeaSmartCoordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    for zone in coordinator.zones.values():
        if not coordinator.is_zone_enabled(zone.nr):
            continue
        entities.extend(
            NeaSmartZoneBinarySensor(coordinator, entry, zone, field)
            for field in HEATAREA_FIELDS
            if field.platform == PLATFORM_BINARY_SENSOR
        )
    entities.extend(
        NeaSmartDeviceBinarySensor(coordinator, entry, field)
        for field in DEVICE_FIELDS
        if field.platform == PLATFORM_BINARY_SENSOR
    )
    for io_nr, heatarea_nr in sorted(coordinator.io_devices.items()):
        zone = coordinator.zones.get(heatarea_nr)
        if zone is None or not coordinator.is_zone_enabled(zone.nr):
            continue
        entities.append(NeaSmartIODeviceBatterySensor(coordinator, entry, zone, io_nr))
    async_add_entities(entities)


class NeaSmartZoneBinarySensor(NeaSmartZoneEntity, BinarySensorEntity):
    """A boolean flag of a heat area."""

    def __init__(
        self,
        coordinator: NeaSmartCoordinator,
        entry: ConfigEntry,
        zone: Zone,
        field: HeatAreaField,
    ) -> None:
        """Initialise the binary sensor for one heat area field."""
        super().__init__(coordinator, entry, zone, field)
        self._attr_device_class = field.device_class

    @property
    def is_on(self) -> bool | None:
        """Return whether the flag is set."""
        code = as_int(self.raw_value)
        if code is None:
            return None
        return code != 0


class NeaSmartIODeviceBatterySensor(
    CoordinatorEntity[NeaSmartCoordinator], BinarySensorEntity
):
    """Diagnostic binary sensor reporting a weak IO device battery."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "iodevice_battery"

    def __init__(
        self,
        coordinator: NeaSmartCoordinator,
        entry: ConfigEntry,
        zone: Zone,
        io_nr: int,
    ) -> None:
        """Initialise the battery sensor for one IO device.

        Args:
            coordinator: The shared coordinator.
            entry: The config entry being set up.
            zone: The heat area the IO device is paired with.
            io_nr: The ``nr`` attribute of the ``IODEVICE`` element.
        """
        super().__init__(coordinator)
        self._io_nr = io_nr
        self._attr_unique_id = f"{entry.entry_id}_iodevice_{io_nr}_battery"
        self._attr_device_info = zone_device_info(coordinator.hass, entry, zone)

    @property
    def _battery(self) -> int | None:
        """Return the last reported battery code (0 empty, 1 weak, 2 good)."""
        io_device = self.coordinator.io_device(self._io_nr)
        if io_device is None:
            return None
        return as_int(io_device.get("BATTERY"))

    @property
    def available(self) -> bool:
        """Return whether the base reports this IO device."""
        return super().available and self._battery is not None

    @property
    def is_on(self) -> bool | None:
        """Return whether the battery is weak or empty."""
        battery = self._battery
        if battery is None:
            return None
        return battery < 2


class NeaSmartDeviceBinarySensor(NeaSmartDeviceEntity, BinarySensorEntity):
    """A boolean flag of the base itself."""

    def __init__(
        self,
        coordinator: NeaSmartCoordinator,
        entry: ConfigEntry,
        field: DeviceField,
    ) -> None:
        """Initialise the binary sensor for one device level field."""
        super().__init__(coordinator, entry, field)
        self._attr_device_class = field.device_class

    @property
    def is_on(self) -> bool | None:
        """Return whether the flag is set."""
        code = as_int(self.raw_value)
        if code is None:
            return None
        return code != 0
