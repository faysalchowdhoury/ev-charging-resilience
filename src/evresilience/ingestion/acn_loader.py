from __future__ import annotations

import os
from dataclasses import dataclass

from evresilience.ingestion.base import BaseLoader, SourceSpec

SPEC = SourceSpec(
    key="acn",
    name="Caltech ACN-Data",
    access="registration",
    evidence_class="observed",
    urls=("https://ev.caltech.edu/dataset",),
    caveats=(
        "Supplementary multi-site sample; not nationally representative.",
        "Sessions do not establish failed-attempt denominators or idle-port outages.",
    ),
)

TOKEN_ENV = "ACN_API_TOKEN"


def token_from_env() -> str | None:
    """Credentials come from the environment only; never from YAML or code."""
    return os.environ.get(TOKEN_ENV) or None


@dataclass
class AcnLoader(BaseLoader):
    def __post_init__(self) -> None:
        self.spec = SPEC
        self.canonical_fields = ("session_id", "site_id", "connect_time")
