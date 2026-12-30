"""Summarize Millbrae transit activity for multiple model runs."""

import argparse
from copy import copy
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


HERE = Path(__file__).resolve().parent
DEFAULT_STATIONS = HERE / "millbrae_station_nodes_info.xlsx"
OUTPUT_DIR = Path("E:\\Box\\Modeling and Surveys\\Share Data\\plan-bay-area-2050plus\\specific_request\\Millbrae station ridership transfer forecast")
DEFAULT_OUTPUT_DEBUG = OUTPUT_DIR / "millbrae_transit_summary_2023_2035_2040_2050_debug.xlsx"
DEFAULT_OUTPUT = OUTPUT_DIR / "millbrae_transit_summary_2023_2035_2040_2050.xlsx"
DEFAULT_RUNS = {
    "2023": Path(r"M:\Application\Model One\RTP2025\IncrementalProgress\2023_TM161_IPA_35"),
    "2035": Path(r"M:\Application\Model One\RTP2025\Blueprint\2035_TM161_FBP_Plan_16"),
    "2040": Path(r"M:\Application\Model One\RTP2025\Blueprint\2040_TM161_FBP_Plan_01"),
    "2050": Path(r"M:\Application\Model One\RTP2025\Blueprint\2050_TM161_FBP_Plan_16"),
    "2050PlanMinusTrn": Path(r"M:\Application\Model One\RTP2025\Blueprint\2050_TM161_FBP_Plan_16_minusTrn_01"),
}

NODE_COLUMNS = [
    "Station Node (baseline)",
    "Station Node (Project scenario)",
    "Access Node",
    "Xfer Node",
    "Walk Funnel Node",
    "PNR node",
]
OPERATORS = {
    14: "Caltrain Shuttle",
    24: "SamTrans",
    80: "SamTrans",
    120: "BART",
    130: "Caltrain",
}
PERIODS = ("ea", "am", "md", "pm", "ev")
ACCESS_EGRESS = (("wlk", "wlk"), ("drv", "wlk"), ("wlk", "drv"))
PATHS = ("loc", "lrf", "exp", "hvy", "com")


def read_inputs(links_path, stations_path):
    stations = pd.read_excel(stations_path, sheet_name="Sheet1")
    required_station_columns = {"Operator", *NODE_COLUMNS}
    missing = required_station_columns - set(stations.columns)
    if missing:
        raise ValueError(f"Missing station workbook columns: {sorted(missing)}")

    links = pd.read_csv(
        links_path,
        usecols=[
            "A", "B", "mode", "name", "stopA", "stopB", "AB_VOL",
            "AB_BRDA", "AB_XITB", "timeperiod", "source",
        ],
    )
    expected_sources = {
        f"trnlink{period}_{access}_{path}_{egress}.csv"
        for period in PERIODS
        for access, egress in ACCESS_EGRESS
        for path in PATHS
    }
    actual_sources = set(links["source"].dropna())
    if actual_sources != expected_sources:
        raise ValueError(
            f"Unexpected assignment sources; missing={sorted(expected_sources - actual_sources)}, "
            f"extra={sorted(actual_sources - expected_sources)}"
        )
    if set(links["timeperiod"].dropna()) != set(PERIODS):
        raise ValueError("The link file does not contain exactly the five expected periods.")
    for column in ("A", "B", "mode", "stopA", "stopB", "AB_VOL", "AB_BRDA", "AB_XITB"):
        links[column] = pd.to_numeric(links[column], errors="raise")
    return links, stations


def station_references(stations):
    references = stations.melt(
        id_vars=["Operator"],
        value_vars=NODE_COLUMNS,
        var_name="Node role",
        value_name="Node",
    )
    numeric_nodes = pd.to_numeric(references["Node"], errors="coerce")
    invalid = numeric_nodes.isna() & references["Node"].notna()
    invalid &= references["Node"].astype(str).str.strip().str.lower() != "n/a"
    if invalid.any():
        raise ValueError(f"Invalid station node values: {references.loc[invalid, 'Node'].tolist()}")
    references["Node"] = numeric_nodes
    references = references.dropna(subset=["Node"]).copy()
    if (references["Node"] % 1 != 0).any():
        raise ValueError("The station workbook contains a non-integer node number.")
    references["Node"] = references["Node"].astype(int)
    return references.sort_values(["Node", "Node role", "Operator"]).reset_index(drop=True)


def copy_node_reference_sheet(workbook, stations_path):
    source_workbook = load_workbook(stations_path)
    try:
        source = source_workbook["Sheet1"]
        target = workbook.create_sheet("Node references")
        for row in source.iter_rows():
            for cell in row:
                copied = target[cell.coordinate]
                copied.value = cell.value
                font = copy(cell.font)
                if font.scheme and font.name:
                    # Preserve the source typeface instead of the destination theme's font.
                    font.scheme = None
                copied.font = font
                copied.fill = copy(cell.fill)
                copied.border = copy(cell.border)
                copied.alignment = copy(cell.alignment)
                copied.number_format = cell.number_format
                copied.protection = copy(cell.protection)
                if cell.hyperlink:
                    copied.hyperlink = copy(cell.hyperlink)
                if cell.comment:
                    copied.comment = copy(cell.comment)

        for key, dimension in source.row_dimensions.items():
            target.row_dimensions[key] = copy(dimension)
            target.row_dimensions[key].worksheet = target
        for key, dimension in source.column_dimensions.items():
            target.column_dimensions[key] = copy(dimension)
            target.column_dimensions[key].worksheet = target
        for merged_range in source.merged_cells.ranges:
            target.merge_cells(str(merged_range))
        target.sheet_format = copy(source.sheet_format)
        target.sheet_properties = copy(source.sheet_properties)
        target.views = copy(source.views)
        target.sheet_view.tabSelected = False
        target.auto_filter = copy(source.auto_filter)
        target.page_margins = copy(source.page_margins)
        target.page_setup = copy(source.page_setup)
        target.print_options = copy(source.print_options)
    finally:
        source_workbook.close()


def summarize_stops(links, references):
    nodes = set(references["Node"])
    linehaul = links[links["mode"] >= 10]
    boarding = linehaul[(linehaul["A"].isin(nodes)) & (linehaul["stopA"] == 1)].copy()
    alighting = linehaul[(linehaul["B"].isin(nodes)) & (linehaul["stopB"] == 1)].copy()

    for frame, side, stop, field in (
        (linehaul, "A", "stopA", "AB_BRDA"),
        (linehaul, "B", "stopB", "AB_XITB"),
    ):
        invalid = frame[frame[side].isin(nodes) & frame[field].fillna(0).ne(0) & frame[stop].ne(1)]
        if not invalid.empty:
            raise ValueError(f"Found nonzero {field} at {side} without a stop flag.")

    boarding = boarding.rename(columns={"A": "Node", "mode": "Mode", "name": "Line"})
    boarding["Boardings"] = boarding["AB_BRDA"].fillna(0)
    boarding["Alightings"] = 0.0
    alighting = alighting.rename(columns={"B": "Node", "mode": "Mode", "name": "Line"})
    alighting["Boardings"] = 0.0
    alighting["Alightings"] = alighting["AB_XITB"].fillna(0)
    columns = ["Node", "Mode", "Line", "Boardings", "Alightings"]
    lines = pd.concat([boarding[columns], alighting[columns]], ignore_index=True)
    if lines["Line"].isna().any():
        raise ValueError("A line-haul stop record has no line name.")
    lines = lines.groupby(["Node", "Mode", "Line"], as_index=False)[["Boardings", "Alightings"]].sum()
    lines["Operator"] = lines["Mode"].map(
        lambda mode: OPERATORS.get(mode, f"Unmapped mode {mode}")
    )

    node_info = references.groupby("Node", as_index=False).agg(
        # Station=("Station", lambda values: "; ".join(sorted(set(values.dropna().astype(str))))),
        **{"Node roles": ("Node role", lambda values: "; ".join(sorted(set(values))))},
    )
    lines = node_info.merge(lines, on="Node", how="left")
    lines["Operator"] = lines["Operator"].fillna("No observed line-haul stop")
    lines["Line"] = lines["Line"].fillna("")
    lines[["Boardings", "Alightings"]] = lines[["Boardings", "Alightings"]].fillna(0)
    lines = lines[["Node", "Node roles", "Operator", "Mode", "Line", "Boardings", "Alightings"]]
    lines = lines.sort_values(["Node", "Operator", "Mode", "Line"], na_position="last")
    operators = lines.groupby(
        ["Node", "Node roles", "Operator"], as_index=False, dropna=False
    )[["Boardings", "Alightings"]].sum()
    return lines, operators


def workbook_node(stations, operator, column):
    rows = stations.loc[stations["Operator"] == operator, column]
    if len(rows) != 1 or pd.isna(rows.iloc[0]):
        raise ValueError(f"Expected exactly one {operator} {column} value in the station workbook.")
    value = pd.to_numeric(rows.iloc[0], errors="raise")
    if value % 1:
        raise ValueError(f"Non-integer node for {operator} {column}: {value}")
    return int(value)


def parse_run(value):
    try:
        year, directory = value.split("=", 1)
        if not directory:
            raise ValueError("the directory is empty")
        return int(year), Path(directory)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use YEAR=MODEL_RUN_DIRECTORY") from exc


def add_caltrain_zero_rows(lines, references):
    caltrain_nodes = references[
        (references["Operator"] == "Caltrain")
        & references["Node role"].isin(
            ["Station Node (baseline)", "Station Node (Project scenario)"]
        )
    ]["Node"].unique()
    if len(caltrain_nodes) != 2:
        raise ValueError("Expected two distinct Caltrain station nodes in the reference workbook.")

    lines = lines.copy()
    for node in caltrain_nodes:
        current = lines[(lines["Node"] == node) & (lines["Operator"] == "Caltrain")]
        if not current.empty:
            continue
        reference = lines[lines["Node"] == node].iloc[0]
        lines = lines[~((lines["Node"] == node) & (lines["Operator"] == "No observed line-haul stop"))]
        placeholder = pd.DataFrame([{
            "Node": node,
            "Node roles": reference["Node roles"],
            "Operator": "Caltrain",
            "Mode": 130,
            "Line": "",
            "Boardings": 0.0,
            "Alightings": 0.0,
        }])
        lines = pd.concat([lines, placeholder], ignore_index=True)

    lines["Record status"] = "Observed stop record"
    lines.loc[lines["Line"] == "", "Record status"] = "No observed line-haul stop"
    lines.loc[
        (lines["Line"] == "") & (lines["Operator"] == "Caltrain"), "Record status"
    ] = "No observed Caltrain stop"
    lines = lines.sort_values(["Node", "Operator", "Mode", "Line"], na_position="last")
    operators = lines.groupby(
        ["Node", "Node roles", "Operator"], as_index=False, dropna=False
    )[["Boardings", "Alightings"]].sum()
    return lines, operators


def specified_links(stations):
    bart = workbook_node(stations, "BART", "Station Node (Project scenario)")
    caltrain = workbook_node(stations, "Caltrain", "Station Node (baseline)")
    result = set()
    for operator, station in [("BART", bart), ("Caltrain", caltrain)]:
        for column, mode in [("Xfer Node", 3), ("Walk Funnel Node", 5), ("PNR node", 4)]:
            other = workbook_node(stations, operator, column)
            result.update([(mode, other, station), (mode, station, other)])
    result.update([(3, bart, caltrain), (3, caltrain, bart)])
    return {bart, caltrain}, result


def movement_description(mode, a, b, station_nodes):
    a_is_station = a in station_nodes
    b_is_station = b in station_nodes
    if a_is_station and b_is_station:
        return "Transfer link between station nodes", f"{a}; {b}"
    station = a if a_is_station else b
    direction = "away from" if a_is_station else "toward"
    kind = {3: "Transfer/Access link", 4: "Drive funnel (PNR)", 5: "Walk funnel"}[mode]
    return f"{kind} {direction} station node", str(station)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stations", type=Path, default=DEFAULT_STATIONS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output-debug", type=Path, default=DEFAULT_OUTPUT_DEBUG)
    parser.add_argument(
        "--run", action="append", type=parse_run, metavar="YEAR=MODEL_RUN_DIRECTORY",
        help="Repeat to replace the default list of model runs.",
    )
    args = parser.parse_args()
    runs = dict(args.run) if args.run else DEFAULT_RUNS
    if args.run and len(runs) != len(args.run):
        parser.error("Each --run must use a different year.")
    if args.output.resolve() == args.stations.resolve():
        parser.error("The output must not overwrite the station reference workbook.")
    if args.output_debug.resolve() == args.stations.resolve():
        parser.error("The debug output must not overwrite the station reference workbook.")

    line_frames = []
    operator_frames = []
    support_by_year = {}
    sources = []
    references = None
    all_link_keys = set()
    for year, run in sorted(runs.items()):
        links_path = run / "OUTPUT" / "trn" / "trnlink.csv"
        if args.output.resolve() == links_path.resolve():
            parser.error("The output must not overwrite an input link file.")
        if args.output_debug.resolve() == links_path.resolve():
            parser.error("The debug output must not overwrite an input link file.")
        links, stations = read_inputs(links_path, args.stations)
        current_refs = station_references(stations)
        if references is None:
            references = current_refs
            station_nodes, configured = specified_links(stations)
            all_link_keys.update(configured)
        elif not references.equals(current_refs):
            raise ValueError("The station reference changed during processing.")

        lines, _ = summarize_stops(links, references)
        lines, operators = add_caltrain_zero_rows(lines, references)
        for frame in (lines, operators):
            frame.insert(0, "Year", year)
            frame.insert(1, "Model run", run.name)
        line_frames.append(lines)
        operator_frames.append(operators)

        support = links[
            links["mode"].isin([3, 4, 5])
            & (links["A"].isin(station_nodes) | links["B"].isin(station_nodes))
        ]
        support = support.groupby(["mode", "A", "B"], as_index=False).agg(
            volume=("AB_VOL", "sum"), records=("AB_VOL", "size")
        )
        values = {
            (int(row.mode), int(row.A), int(row.B)): (row.volume, row.records)
            for row in support.itertuples(index=False)
        }
        support_by_year[year] = values
        all_link_keys.update(values)
        sources.append({"Year": year, "Model run": run.name, "Link source": str(links_path)})
        print(f"Processed {year}: {links_path}")

    movement_rows = []
    for year, run in sorted(runs.items()):
        for mode, a, b in sorted(all_link_keys):
            description, station = movement_description(mode, a, b, station_nodes)
            volume, records = support_by_year[year].get((mode, a, b), (0.0, 0))
            movement_rows.append({
                "Year": year, "Model run": run.name, "Movement": description,
                "Station node": station, "A": a, "B": b, "Mode": mode,
                "Daily volume": volume,
                "Link record observed": "Yes" if records else "No",
            })

    movements = pd.DataFrame(movement_rows)
    # movements_clean = movements.loc[(movements['Year'] == "2023") & (movements['Link record observed'] == 'Yes')]
    movements_clean = movements.loc[movements['Link record observed'] == 'Yes']
    lines = pd.concat(line_frames, ignore_index=True)
    operators = pd.concat(operator_frames, ignore_index=True)
    operators_clean = operators.loc[operators['Operator'] != 'No observed line-haul stop']
    notes = pd.DataFrame({"README": [
        "Data summarized by MTC staff to support City of Millbrae's future Millbrae Multimodal Integrated Station concept plan project."
        "The data should be used for this purpose only and not for any other analysis. The data should not be redistributed without permission.",
        "Documentation on transit mode: https://github.com/BayAreaMetro/modeling-website/wiki/TransitModes."
        "Documentation on transit support links: https://github.com/BayAreaMetro/modeling-website/wiki/TransitNetworkCoding.",
    ]})
    notes_detail = pd.DataFrame({"Notes": [
        "Daily totals sum all five periods and 15 access/path segments per period.",
        "Boardings are AB_BRDA at A; alightings are AB_XITB at B. Values are passenger events.",
        "All numeric station and auxiliary nodes from the reference workbook are included.",
        "Both Caltrain station nodes have a Caltrain row in every year; an unobserved stop is shown as zero.",
        "A zero or absent output record does not establish whether an unused stop or link exists in the network.",
        "All observed operators at a node are included, even if not named for it in the reference.",
        "Line names are raw assignment names, including BART pseudo-lines; no pseudo-line reassignment is applied.",
        "Movements include the reference links plus all observed mode 3, 4 and 5 links incident to the two station nodes.",
        "A link between station nodes is shown once per direction, not once for each endpoint.",
        "Mode 3 is a transfer link, but its volume is not necessarily a vehicle-to-vehicle transfer count.",
        "Funnel volumes are link movements, not operator-specific totals or counts of vehicles.",
        "Node 14461 is shared in some years; funnel links do not by themselves identify a complete journey.",
        "Blank Station values mean the reference workbook did not supply a station name for those nodes.",
        f"Station-node reference: {args.stations.resolve()}",
    ]})
    with pd.ExcelWriter(args.output, engine="openpyxl") as writer:
        copy_node_reference_sheet(writer.book, args.stations)
        operators_clean.to_excel(writer, sheet_name="Volumes_by_Station_Operator", index=False)
        movements_clean.to_excel(writer, sheet_name="Access_Egress", index=False)
        notes.to_excel(writer, sheet_name="README", index=False)
        for worksheet in writer.sheets.values():
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            for column in worksheet.columns:
                letter = column[0].column_letter
                width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column)
                worksheet.column_dimensions[letter].width = min(width + 2, 70)
    print(f"Wrote {args.output.resolve()}")
    with pd.ExcelWriter(args.output_debug, engine="openpyxl") as writer:
        copy_node_reference_sheet(writer.book, args.stations)
        operators.to_excel(writer, sheet_name="Volumes_debug", index=False)
        lines.to_excel(writer, sheet_name="Station lines_debug", index=False)
        movements.to_excel(writer, sheet_name="Access_Egress_debug", index=False)
        pd.DataFrame(sources).to_excel(writer, sheet_name="Run sources", index=False)
        notes_detail.to_excel(writer, sheet_name="README", index=False)
        for worksheet in writer.sheets.values():
            if worksheet.title == "Node references":
                continue
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            for column in worksheet.columns:
                letter = column[0].column_letter
                width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column)
                worksheet.column_dimensions[letter].width = min(width + 2, 70)
    print(f"Wrote {args.output_debug.resolve()}")

if __name__ == "__main__":
    main()
