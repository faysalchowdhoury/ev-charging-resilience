from datetime import UTC, datetime

import pytest

NOW = datetime(2026, 12, 22, tzinfo=UTC)


@pytest.fixture
def prov():
    """Provenance kwargs for a fixture record (marked synthetic)."""
    return dict(
        source_name="SYNTHETIC_FIXTURE", source_release="t", retrieval_timestamp=NOW,
        source_record_id="r1", evidence_class="observed", is_synthetic_fixture=True,
    )
