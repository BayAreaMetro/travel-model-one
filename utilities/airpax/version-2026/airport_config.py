"""Shared constants for the airport passenger demand build/assembly scripts.

Imported by both ``build_parameters.py`` and ``make_air_passenger_demand.py``
so the access-mode/TOD vocabulary and parameter file names cannot drift apart
between the two scripts.
"""

from __future__ import annotations

import pandas as pd

TOD_ORDER = ("EA", "AM", "MD", "PM", "EV")

# Maps each non-transit access-mode code to a human-readable name, e.g. for
# logging. Iterating this dict yields the codes in the order below.
ACCESS_MODES = {
    "ES": "escort/curb drop-off",
    "PK": "parking",
    "RN": "rental car",
    "TX": "taxi",
    "LI": "limo",
    "VN": "van/shared shuttle",
    "HT": "hotel shuttle",
    "CH": "charter/other",
}

AIRPORTS = ("OAK", "SFO", "SJC")
DIRECTIONS = ("from", "to")
EXPECTED_N_TAZ = 1454
MODEL_YEARS = (2023, 2050)

# Internal TAZ occupied by each airport.
AIRPORT_TAZ = {"OAK": 874, "SFO": 239, "SJC": 434}

# User-maintained configuration and assumption files (prefix `user_input_airport_`).
USER_INPUT_PARAMETER_FILES = {
    "airport_passenger_targets": "user_input_airport_passenger_targets.csv",
    "vehicle_occupancy": "user_input_airport_non_transit_vehicle_occupancy.csv",
    "airport_non_transit_tod_shares": "user_input_airport_non_transit_tod_shares.csv",
    "airport_non_transit_access_mode_shares": "user_input_airport_non_transit_access_mode_shares.csv",
    "airport_transit_tod_shares": "user_input_airport_transit_tod_shares.csv",
    "airport_transit_mode_shares": "user_input_airport_transit_mode_shares.csv",
}

# Source-derived parameter files (prefix `derived_airport_`), built by build_parameters.py.
DERIVED_PARAMETER_FILES = {
    "super_district_shares": "derived_airport_non_transit_super_district_shares.csv",
    "airport_non_transit_submode_shares": "derived_airport_non_transit_submode_shares.csv",
    "airport_non_transit_zone_access_mode_shares": "derived_airport_non_transit_zone_access_mode_shares.csv",
    "airport_transit_zone_shares": "derived_airport_transit_zone_shares.csv",
}


def build_output_file_map() -> pd.DataFrame:
    """Generate the airport/direction/model-year output-file configuration.

    Replaces the former ``user_input_airport_output_file_map.csv``, which was
    a fully mechanical cross-product of AIRPORTS x MODEL_YEARS x DIRECTIONS
    with a constant ``airport_taz`` per airport (``AIRPORT_TAZ``) and
    ``taz_min``/``taz_max`` of 1/``EXPECTED_N_TAZ`` for every row.
    """
    rows = [
        {
            "file_name": f"{year}_{direction}{airport}",
            "airport": airport,
            "direction": direction,
            "year": year,
            "airport_taz": AIRPORT_TAZ[airport],
            "taz_min": 1,
            "taz_max": EXPECTED_N_TAZ,
        }
        for airport in AIRPORTS
        for year in MODEL_YEARS
        for direction in DIRECTIONS
    ]
    return pd.DataFrame(rows)

