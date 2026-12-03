"""Applications package and automatic slot initialization."""

from backend.apps.base import AppManifest, SoftkeyConfig, registry
from backend.apps.slots import register_default_slots

register_default_slots(registry)

__all__ = ["AppManifest", "SoftkeyConfig", "registry"]
