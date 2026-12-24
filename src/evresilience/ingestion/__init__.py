from evresilience.ingestion.acn_loader import AcnLoader
from evresilience.ingestion.afdc_history_loader import AfdcHistoryLoader
from evresilience.ingestion.afdc_loader import AfdcLoader
from evresilience.ingestion.census_loader import CensusLoader
from evresilience.ingestion.eagle_i_loader import EagleILoader
from evresilience.ingestion.eia861_loader import Eia861Loader
from evresilience.ingestion.evwatts_loader import EvWattsLoader
from evresilience.ingestion.hpms_loader import HpmsLoader
from evresilience.ingestion.noaa_loader import NoaaIsdLoader
from evresilience.ingestion.npmrds_loader import NpmrdsLoader

LOADERS = {
    "afdc_current": AfdcLoader,
    "afdc_history": AfdcHistoryLoader,
    "evwatts": EvWattsLoader,
    "acn": AcnLoader,
    "npmrds": NpmrdsLoader,
    "noaa_isd": NoaaIsdLoader,
    "eagle_i": EagleILoader,
    "eia861": Eia861Loader,
    "hpms": HpmsLoader,
    "census": CensusLoader,
}

__all__ = ["LOADERS"]
