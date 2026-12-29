# Trip-based Summaries for Sonoma County
# Trip rates by purpose, cross-classified by household size, workers, and vehicles (county-level)
# Trip length distribution by purpose (county and super district)
# Super district- SD trip flows by purpose, including trips to and from other counties
# MOde shares and time-of-day distribution by purpose and dire4ction
# Unweighted sample sizes for each summaries

# %%
import polars as pl
from pathlib import Path
from data_canon.codebook.trips import ModeType, PurposeCategory

# %%
# Load data
survey_dir = Path(r"M:\Development\Travel Model One\Calibration\Version 1.7\2023_BATS_Summaries\pipeline_mt_20261116\survey")
household_df = pl.read_csv(survey_dir / "households_2023.csv")
household_days_df = pl.read_csv(survey_dir / "household_days_2023.csv")
persons_df = pl.read_csv(survey_dir / "persons_2023.csv")
persons_days_df = pl.read_csv(survey_dir / "person_days_2023.csv")
linked_trips = pl.read_csv(survey_dir / "linked_trips_2023.csv")
taz_sd_county = pl.read_csv(r"M:\Development\Travel Model One\Calibration\Version 1.7\2023_BATS_Summaries\pipeline_mt_20261116\ctramp_2023\taz-superdistrict-county.csv")

output_folder = Path(r"E:\Box\Modeling and Surveys\Share Data\bespoke\BATS_2023_Sonoma_Request")

def calculate_trip_rates(
    person_days,
    trips_by_day_purpose,
    purpose_labels,
    group_cols=None,
    weight_profile="analysis"
):
    """Calculate trip rates per person-day by group and destination purpose"""

    labels = sorted(set(purpose_labels))
    if not labels or "Total" in labels:
        raise ValueError("Purpose labels must be nonempty and exclude 'Total'")

    day_weight = f"person_day_weight_{weight_profile}"
    purpose_col = "d_purpose_category_simple"
    day_keys = ["hh_id", "person_day_id"]

    eligible_days = person_days.filter(pl.col(day_weight).fill_null(0) > 0)

    if eligible_days.is_empty():
        raise ValueError("No eligible person-days")

    group_cols = list(group_cols or [])
    overall = not group_cols

    if overall:
        temporary_group = "_overall_group"
        if temporary_group in person_days.columns or temporary_group in trips_by_day_purpose.columns:
            raise ValueError(f"Reserved column already exists: {temporary_group}")
        eligible_days = eligible_days.with_columns(pl.lit("All").alias(temporary_group))
        group_cols = [temporary_group]

    if not eligible_days.filter(
        pl.any_horizontal([pl.col(c).is_null() for c in group_cols])
    ).is_empty():
        raise ValueError("Eligible person-days have missing group values")

    day_totals = eligible_days.group_by(group_cols).agg(
        pl.len().alias("unweighted_days"),
        pl.col(day_weight).sum().alias("weighted_days"),
    )

    purpose_counts = (
        trips_by_day_purpose
        .join(
            eligible_days.select(*day_keys, *group_cols, day_weight),
            on=day_keys,
            how="inner",
            validate="m:1",
        )
        .group_by(*group_cols, purpose_col)
        .agg(
            pl.col("unweighted_trips").sum(),
            (pl.col("unweighted_trips") * pl.col(day_weight))
            .sum()
            .alias("day_weighted_trips"),
        )
    )

    unexpected = purpose_counts.filter(~pl.col(purpose_col).is_in(labels))
    if not unexpected.is_empty():
        raise ValueError("Trips contain purpose labels not included in purpose_labels")

    total_counts = (
        purpose_counts
        .group_by(group_cols)
        .agg(
            pl.col("unweighted_trips").sum(),
            pl.col("day_weighted_trips").sum(),
        )
        .with_columns(pl.lit("Total").alias(purpose_col))
        .select(purpose_counts.columns)
    )

    purposes = pl.DataFrame({purpose_col: labels + ["Total"]})

    result = (
        purposes
        .join(day_totals, how="cross")
        .join(
            pl.concat([purpose_counts, total_counts]),
            on=[*group_cols, purpose_col],
            how="left",
            validate="1:1",
        )
        .with_columns(
            pl.col("unweighted_trips", "day_weighted_trips").fill_null(0)
        )
        .with_columns(
            (pl.col("unweighted_trips") / pl.col("unweighted_days"))
            .alias("unweighted_trip_rate"),
            (pl.col("day_weighted_trips") / pl.col("weighted_days"))
            .alias("weighted_trip_rate"),
        )
        .sort(pl.col(purpose_col) == "Total", purpose_col, *group_cols)
    )

    return result.drop(temporary_group) if overall else result

# %%
# Household Data Prep
# Need to get household size
hh_attribute = (
    household_df.select(
        pl.col("hh_id"),
        pl.col("num_vehicles"),
        pl.col("home_TAZ1454")
    ).join(
        taz_sd_county,
        left_on="home_TAZ1454",
        right_on="ZONE"
    )
    .join(
    persons_df
    .group_by("hh_id")
    .agg(
        pl.len().alias("hh_size"),
        (pl.col("employment").is_in([1, 2, 3, 7, 8])).sum().alias("workers")
    ), 
    on=["hh_id"],
    how="left"
    )
)

hh_attribute = hh_attribute.with_columns(
    pl.when(pl.col("hh_size") >= 4)
    .then(pl.lit("4+"))
    .otherwise(pl.col("hh_size").cast(pl.String))
    .alias("hh_size"),
    pl.when(pl.col("workers") >= 4)
    .then(pl.lit("4+"))
    .otherwise(pl.col("workers").cast(pl.String))
    .alias("workers"),
    pl.when(pl.col("num_vehicles") >= 4)
    .then(pl.lit("4+"))
    .otherwise(pl.col("num_vehicles").cast(pl.String))
    .alias("num_vehicles")
)

persons_days_df = (
    persons_days_df
    .join(
        hh_attribute,
        on= ["hh_id"],
        how="left"
    )
)


# %%
# Trips Data Prep
weight_profile = "analysis"
group_cols = []

trip_totals = (
    linked_trips
    .filter(pl.col(f"linked_trip_weight_{weight_profile}").fill_null(0)> 0)
    .group_by("hh_id", "person_day_id")
    .agg(
        pl.len().alias("unweighted_trips"),
        pl.col(f"linked_trip_weight_{weight_profile}").sum().alias("weighted_trip")
    )
)
# Map trip Purposes to simplified categories labels
category_map = {
    1: "Home",
    2: "Work",
    3: "Work",
    4: "School",
    5: "School",
    6: "Escort",
    7: "Shop",
    8: "Meal",
    9: "Social",
    10: "Errand",
    11: "Other",
    12: "Other",
    13: "Other"
}
linked_trips = linked_trips.with_columns(
    pl.col("d_purpose_category").replace_strict(PurposeCategory.to_dict(), default="Missing", return_dtype=pl.String).alias("d_purpose_category_label"),
    pl.col("d_purpose_category").replace_strict(category_map, default="Other").alias("d_purpose_category_simple")
)

trip_by_dPurpose = (
    linked_trips
    .filter(pl.col(f"linked_trip_weight_{weight_profile}").fill_null(0)> 0)
    .group_by("hh_id", "person_day_id", "d_purpose_category_simple")
    .agg(
        pl.len().alias("unweighted_trips"),
        pl.col(f"linked_trip_weight_{weight_profile}").sum().alias("weighted_trip")
    )
)

#%%
## Calculate trip rates
trip_rates_purpose_all = calculate_trip_rates(
    person_days= persons_days_df,
    trips_by_day_purpose=trip_by_dPurpose,
    purpose_labels=category_map.values(),
    weight_profile= weight_profile
)

trip_rates_purpose_all_cross = calculate_trip_rates(
    person_days= persons_days_df,
    trips_by_day_purpose=trip_by_dPurpose,
    purpose_labels=category_map.values(),
    weight_profile= weight_profile,
    group_cols=["hh_size", "workers", "num_vehicles"]
)

#%%
# Filtered for Sonoma County
sonoma_person_days = persons_days_df.filter(
    pl.col("COUNTY_NAME") == "Sonoma"
)

#%%
trip_rates_purpose_sonoma = calculate_trip_rates(
    person_days= sonoma_person_days,
    trips_by_day_purpose=trip_by_dPurpose,
    purpose_labels=category_map.values(),
    weight_profile= weight_profile
)

trip_rates_purpose_cross_sonoma = calculate_trip_rates(
    person_days= sonoma_person_days,
    trips_by_day_purpose=trip_by_dPurpose,
    purpose_labels=category_map.values(),
    weight_profile= weight_profile,
    group_cols=["hh_size", "workers", "num_vehicles"]
)

trip_rates_purpose_sonoma.write_csv(output_folder / "sonoma_trip_rates_purposes.csv")

trip_rates_purpose_cross_sonoma.write_csv(output_folder / "sonoma_trip_rates_purpose_cross.csv")

# %%
# Trip length Distributions by Purpose
# County and Super-District
# Trip Length Function
def calculate_trip_length_distribution(
  linked_trips,
  weight_profile="analysis",
  distance_column="distance_meters"
  ):
    weight_col = f"linked_trip_weight_{weight_profile}"    
    linked_trips = (
        linked_trips
        .filter(pl.col(weight_col).fill_null(0) > 0)
    )

    invalid_distance = linked_trips.filter(
        pl.col(distance_column).is_null()
        | ~pl.col(distance_column).is_finite()
        | (pl.col(distance_column) < 0)
    )

    print(f"Trips excluded for invalid distance : {invalid_distance.height}")

    trip_length_distribution = (
        linked_trips
        .filter(
            pl.col(distance_column).is_not_null()
            & pl.col(distance_column).is_finite()
            & (pl.col(distance_column) >= 0)
        )
        .with_columns(
            (pl.col(distance_column) / 1609.344)
            .floor()
            .clip(upper_bound=50)
            .cast(pl.Int64)
            .alias("distance_bin")
        )
        .group_by("d_purpose_category_simple", "distance_bin")
            .agg(
                pl.len().alias("unweighted_trips"),
                pl.col(weight_col).sum().alias("weighted_trips"),
            )
        .with_columns(
            (
                pl.col("unweighted_trips")
                / pl.col("unweighted_trips").sum().over("d_purpose_category_simple")
            ).alias("unweighted_share"),
            (
                pl.col("weighted_trips")
                / pl.col("weighted_trips").sum().over("d_purpose_category_simple")
            ).alias("weighted_share"),
        )
        .sort("d_purpose_category_simple", "distance_bin")
    )

    return trip_length_distribution   
    
# %%
# Sonoma County Trip Filter/Data Prep
# Trips originating or ending in Sonoma
linked_trips_join = (
    linked_trips
    .join(
    taz_sd_county.select(
        pl.col("ZONE"),
        pl.exclude("ZONE").name.prefix("Orig_")
    ),
    left_on="o_TAZ1454",
    right_on="ZONE",
    how="left"
    )
    .join(
        taz_sd_county.select(
            pl.col("ZONE"),
            pl.exclude("ZONE").name.prefix("Dest_")
        ),
        left_on="d_TAZ1454",
        right_on="ZONE",
        how="left"
    )
)

sonoma_trips = linked_trips_join.filter(
    (pl.col("Orig_COUNTY_NAME") == "Sonoma")
    | (pl.col("Dest_COUNTY_NAME") == "Sonoma")
)

# %%
# Calculate trip length
sonoma_trip_length = calculate_trip_length_distribution(
    linked_trips=sonoma_trips
)

sonoma_trip_length.write_csv(output_folder / "sonoma_trip_length.csv")

#%%
# Calculate trip length by SD
sonoma_districts = taz_sd_county.filter(pl.col("COUNTY_NAME") == "Sonoma").select(pl.col("SD_NAME")).unique().to_series().to_list()

sd_distributions = []

for district in sonoma_districts:
    print(district)
    district_trips = sonoma_trips.filter(
        (pl.col("Orig_SD_NAME") == district)
        | (pl.col("Dest_SD_NAME") == district)
    )
    print(district_trips.height)
    distribution = calculate_trip_length_distribution(
        linked_trips = district_trips
    ).with_columns(pl.lit(district).alias("superdistrict"))

    sd_distributions.append(distribution)

sonoma_sd_trip_length = pl.concat(sd_distributions).sort(
    "superdistrict", "d_purpose_category_simple", "distance_bin"
)

sonoma_sd_trip_length.write_csv(output_folder / "sonoma_sd_trip_length.csv")

# %%
## SD to SD Trip Flows by Purposes (including other counties)
weight_col = f"linked_trip_weight_{weight_profile}" 
linked_trips_join = linked_trips_join.filter(
     ((pl.col("o_TAZ1454").is_not_null()) & pl.col("d_TAZ1454").is_not_null() )
)

trip_flow = (
    linked_trips_join
    .sort("Orig_SD", "Dest_SD")
    .pivot(
    on="Dest_SD_NUM_NAME",
    index="Orig_SD_NUM_NAME",
    values=weight_col,
    aggregate_function="sum",
    maintain_order=True,
    sort_columns=True
    )
)

trip_flow_unweighted = (
    linked_trips_join
    .sort("Orig_SD", "Dest_SD")
    .pivot(
    on="Dest_SD_NUM_NAME",
    index="Orig_SD_NUM_NAME",
    values=weight_col,
    aggregate_function="len",
    maintain_order=True,
    sort_columns=True
    )
)

trip_flow.write_csv(output_folder /"trip_flow_weighted.csv")
trip_flow_unweighted.write_csv(output_folder / "trip_flow_unweighted.csv")

#%%
# Trip Flows by Purposes
trip_flow_purpose_weighted = (
    linked_trips_join
    .sort("d_purpose_category_simple", "Orig_SD", "Dest_SD")
    .pivot(
        on = "Dest_SD_NUM_NAME",
        index = ["d_purpose_category_simple", "Orig_SD_NUM_NAME"],
        values=weight_col,
        aggregate_function="sum",
        maintain_order=True,
        sort_columns=True
    )
)

trip_flow_purpose_unweighted = (
    linked_trips_join
    .sort("d_purpose_category_simple", "Orig_SD", "Dest_SD")
    .pivot(
        on = "Dest_SD_NUM_NAME",
        index = ["d_purpose_category_simple", "Orig_SD_NUM_NAME"],
        values=weight_col,
        aggregate_function="len",
        maintain_order=True,
        sort_columns=True
    )
)

trip_flow_purpose_unweighted.write_csv(output_folder / "trip_flow_by_purpose_unweighted.csv")
trip_flow_purpose_weighted.write_csv(output_folder / "trip_flow_by_purpose_weighted.csv")

# %%
# Mode Share and Time-of-Day distribution by purpose and direction
weight_col = f"linked_trip_weight_{weight_profile}"

summary_trips = (
    sonoma_trips
    .filter(pl.col(weight_col).fill_null(0) > 0)
    .with_columns(
        pl.col("mode_type")
        .replace_strict(ModeType.to_dict(), default="Unknown", return_dtype=pl.String)
        .alias("mode_label"),

        pl.col("tour_direction")
        .replace_strict(
            {1: "Outbound", 2: "Inbound"},
            default="Unknown",
            return_dtype=pl.String,
        )
        .alias("direction"),

        pl.col("depart_time")
        .cast(pl.String)
        .str.to_datetime(strict=False)
        .alias("departure_datetime"),
    )
    .with_columns(pl.col("departure_datetime").dt.hour().alias("departure_hour"))
    .with_columns(
        pl.when(pl.col("departure_hour").is_null()).then(pl.lit("Unknown"))
        .when(pl.col("departure_hour") <= 5).then(pl.lit("EA"))
        .when(pl.col("departure_hour") <= 10).then(pl.lit("AM"))
        .when(pl.col("departure_hour") <= 15).then(pl.lit("MD"))
        .when(pl.col("departure_hour") <= 19).then(pl.lit("PM"))
        .otherwise(pl.lit("EV"))
        .alias("time_period")
    )
)

print(
    f"Trips with missing or unparsed departure time: "
    f"{summary_trips.filter(pl.col('departure_datetime').is_null()).height}"
)


def summarize_distribution(trips, category, weight_col):
    groups = ["d_purpose_category_simple", "direction"]

    return (
        trips
        .group_by(*groups, category)
        .agg(
            pl.len().alias("unweighted_trips"),
            pl.col(weight_col).sum().alias("weighted_trips"),
        )
        .with_columns(
            (
                pl.col("unweighted_trips")
                / pl.col("unweighted_trips").sum().over(groups)
            ).alias("unweighted_share"),
            (
                pl.col("weighted_trips")
                / pl.col("weighted_trips").sum().over(groups)
            ).alias("weighted_share"),
        )
        .sort(*groups, category)
    )


mode_share = summarize_distribution(summary_trips, "mode_label", weight_col)
time_distribution = summarize_distribution(summary_trips, "time_period", weight_col)

mode_share.write_csv(output_folder / "mode_share_distribution.csv")
time_distribution.write_csv(output_folder / "time_of_day_distribution.csv")
# %%
