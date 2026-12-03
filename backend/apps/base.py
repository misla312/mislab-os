"""Modular application registry and manifest definitions."""

from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class SoftkeyConfig(BaseModel):
    """Configuration for one of the 4 bottom hardware softkeys."""

    index: int = Field(..., ge=1, le=4)
    label: str = "-"
    action: Optional[str] = None
    enabled: bool = False


def default_app_softkeys() -> List[SoftkeyConfig]:
    """Default softkey bar for an unmounted or minimal module view."""
    return [
        SoftkeyConfig(index=1, label="VOLVER", action="go_home", enabled=True),
        SoftkeyConfig(index=2, label="-", action=None, enabled=False),
        SoftkeyConfig(index=3, label="-", action=None, enabled=False),
        SoftkeyConfig(index=4, label="-", action=None, enabled=False),
    ]


class AppManifest(BaseModel):
    """Metadata required to register a module in the Launcher grid."""

    id: str
    slot: int = Field(..., ge=0, le=3)
    name: str
    subtitle: str = ""
    icon: str = "empty"
    status: str = "EMPTY"
    installed: bool = False
    softkeys: List[SoftkeyConfig] = Field(default_factory=default_app_softkeys)


class AppRegistry:
    """Central registry for dynamically mounted station modules."""

    def __init__(self) -> None:
        self._apps: Dict[str, AppManifest] = {}

    def register(self, manifest: AppManifest) -> None:
        """Register or replace an application module by its ID."""
        self._apps[manifest.id] = manifest

    def get_all(self) -> List[AppManifest]:
        """Return all registered modules sorted by launcher slot index."""
        return sorted(self._apps.values(), key=lambda a: a.slot)

    def get_by_id(self, app_id: str) -> Optional[AppManifest]:
        """Retrieve a module manifest by its unique ID."""
        return self._apps.get(app_id)

    def get_by_slot(self, slot: int) -> Optional[AppManifest]:
        """Retrieve the module assigned to a specific 2x2 grid slot."""
        for app in self._apps.values():
            if app.slot == slot:
                return app
        return None


registry = AppRegistry()
