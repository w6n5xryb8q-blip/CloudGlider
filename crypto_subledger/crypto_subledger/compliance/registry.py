from __future__ import annotations

from typing import Dict, List

from .engine import JurisdictionRules
from .rules import USRules, UKRules, DERules

_REGISTRY: Dict[str, JurisdictionRules] = {
    j.country_code: j for j in [USRules(), UKRules(), DERules()]
}


def get_jurisdiction(country_code: str) -> JurisdictionRules:
    key = country_code.strip().upper()
    if key not in _REGISTRY:
        raise KeyError(f"unknown jurisdiction '{country_code}'. "
                       f"Known: {sorted(_REGISTRY)}")
    return _REGISTRY[key]


def available_jurisdictions() -> List[str]:
    return sorted(_REGISTRY)
