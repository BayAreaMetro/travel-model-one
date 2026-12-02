#%%
from pathlib import Path

import polars as pl

from processing.weighting.core.specs import HouseholdIncome, PumsWeights
from processing.weighting.data_prep.crosswalk import (
    GeographyConfig,
    PumaCrosswalk,
    TargetZoneConfig,
)
from processing.weighting.data_prep.pums_cleaning import clean_pums


pums_dir = Path(r"M:\Development\Travel Model One\Calibration\Version 1.7\2023_BATS_Summaries\pipeline_mt_20261116\ctramp_2023\PUMS")
census_cache_dir = Path(r"M:\Development\Travel Model One\Calibration\Version 1.7\2023_BATS_Summaries\pipeline_mt_20261116\ctramp_2023\PUMS")
county_zones = Path(
    r"E:\GitHub\travel-model-one-tm1.7_calibration\utilities\geographies\region_county.shp"
)

# Read the household file too: the crosswalk uses its household PUMA
# to locate each person record.
households = pl.read_csv(
    pums_dir / "psam_h06.csv",
    columns=["SERIALNO", "PUMA", "NP", "TYPEHUGQ", "WGTP", "HINCP", "ADJINC"],
)
persons = pl.read_csv(
    pums_dir / "psam_p06.csv",
    columns=[
        "SERIALNO", "SPORDER", "PUMA", "PWGTP", "PINCP", "RELSHIPP",
        "AGEP", "ESR", "WKHP", "SCHG",
    ],
)

households = households.with_columns(
    pl.col("HINCP").cast(pl.Float64).fill_null(-60000.0),
    (pl.col("ADJINC").cast(pl.Float64) / 1_000_000).alias("ADJINC"),
)

persons = persons.with_columns(
    pl.col("PINCP").cast(pl.Float64).fill_null(-19999.0),
)

crosswalk = PumaCrosswalk(
    config=GeographyConfig(
        target_zones=TargetZoneConfig(file=str(county_zones), id_field="fipco"),
        resolution=50,
        min_allocation=0.01,
        zone_groups=None,
    ),
    state_fips="06",
    pums_year=2023,
    census_dir=census_cache_dir,
)

def add_person_type(persons: pl.DataFrame) -> pl.DataFrame:
    esr = pl.col("ESR")
    wkhp = pl.col("WKHP")
    schg = pl.col("SCHG")

    employed = esr.is_in([1, 2, 4, 5])
    part_time = employed & wkhp.is_not_null() & (wkhp > 0) & (wkhp < 35)

    persons = persons.with_columns(
        pl.when(part_time)
        .then(pl.lit("part time"))
        .when(employed)
        .then(pl.lit("full time"))
        .otherwise(pl.lit("not employed"))
        .alias("employment_category"),

        pl.when(schg == 0)
        .then(pl.lit("not student"))
        .when(schg.is_between(1, 14, closed = "both"))
        .then(pl.lit("student k12"))
        .when(schg.is_in([15, 16]))
        .then(pl.lit("student college"))
        .otherwise(pl.lit("not student"))
        .alias("student_category")
    ) 

    age = pl.col("AGEP")
    employment = pl.col("employment_category")
    student = pl.col("student_category")

    is_under_5 = age < 5
    is_5_to_15 = age.is_between(5, 15)
    is_16_to_17 = age.is_between(16, 17)
    is_18_to_24 = age.is_between(18, 24)
    is_working_age = age.is_between(25, 64)
    is_senior = (age >= 65)

    is_full_time = employment == "full time"
    is_part_time = employment == "part time"
    is_high_school = student == "student k12"
    is_college = student == "student college"

    type_labels = {
            1: "Full-time worker",
            2: "Part-time worker",
            3: "University student",
            4: "Non-worker",
            5: "Retired",
            6: "Student of driving age",
            7: "Student of non-driving age",
            8: "Child too young for school"
        }

    return persons.with_columns(
        pl.when(is_under_5)
        .then(8)
        .when(is_5_to_15)
        .then(7)
        .when(is_16_to_17 & is_high_school)
        .then(6)
        .when(is_16_to_17 & is_full_time)
        .then(1)
        .when(is_16_to_17 & is_college)
        .then(3)
        .when(is_16_to_17)
        .then(6)
        .when(is_18_to_24 & is_full_time)
        .then(1)
        .when(is_18_to_24 & is_high_school)
        .then(6)
        .when(is_18_to_24 & is_college)
        .then(3)
        .when(is_18_to_24 & is_part_time)
        .then(2)
        .when(is_18_to_24)
        .then(4)
        .when(is_working_age & is_full_time)
        .then(1)
        .when(is_working_age & is_college)
        .then(3)
        .when(is_working_age & is_part_time)
        .then(2)
        .when(is_working_age)
        .then(4)
        .when(is_senior & is_full_time)
        .then(1)
        .when(is_senior & is_college)
        .then(3)
        .when(is_senior & is_part_time)
        .then(2)
        .when(is_senior)
        .then(5)
        .otherwise(4)
        .cast(pl.Int8)
        .alias("person_type")
    ).with_columns(
        pl.col("person_type")
        .replace_strict(type_labels, return_dtype=pl.String)
        .alias ("type")
    )


# Match the pipeline's PUMS cleaning & weight conventions.
# Drop vacant homes, drop group quarters, adjust income, exclude non-relative income, apply pums weight
households, persons = clean_pums(
    households,
    persons,
    pums_weights=PumsWeights.INDEPENDENT,
    household_income=HouseholdIncome.RELATED_MEMBERS,
)

# Match the crosswalk's five-character PUMA IDs; this preserves leading zeroes.
households = households.with_columns(pl.col("PUMA").cast(pl.Utf8).str.zfill(5))
persons = persons.with_columns(pl.col("PUMA").cast(pl.Utf8).str.zfill(5))

_, allocated_persons = crosswalk.allocate_pums_weights(households, persons)

# A PUMS person can intersect multiple county zones. Sum their fractional
# allocated weights so each person is one row in the regional file.
pums_person_region = (
    allocated_persons
    .group_by(["SERIALNO", "SPORDER"])
    .agg(
        pl.col("PWGTP").first().alias("pums_person_weight"),
        pl.col("_xw_PWGTP").sum().alias("person_weight"),
        pl.col("AGEP").first(),
        pl.col("ESR").first(),
        pl.col("WKHP").first(),
        pl.col("SCHG").first(),
    )
    .filter(pl.col("person_weight") > 0)
)


pums_person_region = add_person_type(pums_person_region)
pums_person_region.write_csv(pums_dir / "personData_PUMS_9county.csv")

# %%
