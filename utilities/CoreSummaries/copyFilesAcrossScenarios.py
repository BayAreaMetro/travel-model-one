USAGE = r"""

  Replaces the old summarizeAcrossScenariosUnion.bat but moving into python because .bat files are limited.

  Takes an arg with the ModelRuns.xlsx
  
  optional arguments for dest_dir, status_to_copy, and delete_other_run_files
  ModelRuns.xlsx is the required positional argument.
  --dest_dir /path/to/destination specifies the destination directory.
  --status_to_copy status1,status2 specifies the status values to copy (comma-separated).
  --delete_other_run_files indicates that files related to other runs should be deleted.
  
  sample call with all optional arguments specified:
  python copyFilesAcrossScenarios.py ModelRuns.xlsx --dest_dir . --status_to_copy current --delete_other_run_files n

  Missing OUTPUT\shapefile\network_trn_links.shp files are generated using Cube,
  geopandas, and Wrangler, with the run's network, transit lines, and loaded transit files.
  The converter does not create network_trn_links_long.shp.
  Missing OUTPUT\shapefile\network_links_TAZ.csv files are generated using geopandas
  and the standard TAZ shapefile on the M: drive.

  Off-model workbooks are refreshed once per selected run with a nonblank
  run_offmodel value unless --skip_offmodel_workbook_refresh is specified.
  Refreshing requires Microsoft Excel.

"""
import argparse, os, re, string, pathlib, shutil, sys, tempfile
import pandas
import subprocess

# output_dir -> file_list
COPY_FILES = {
    "OUTPUT":[
        "avgload5period",
        "avgload5period_vehclasses"
    ],
    "OUTPUT\\metrics":[
        "topsheet",
        "scenario_metrics",
        "auto_times",
        "auto_timesbyTimePeriod",
        "parking_costs_tour",
        "parking_costs_tour_destTaz",
        "parking_costs_tour_ptype_destTaz",
        "parking_costs_trip_destTaz",
        "parking_costs_trip_distBins",
        "vmt_vht_metrics_by_taz",
        # "trips_cordon_mode_summary",
        # "truck_trips_by_timeperiod",
        "transit_crowding_complete",
        # "NPA_metrics_Goal_1A_to_1F",
        # "NPA_metrics_Goal_1G_1H",
        # "NPA_metrics_Goal_2",
        # "NPA_metrics_Goal_3A_to_3D",
        # "NPA_metrics_Goal_3E_3F",
        "STIP_congested_VMT_by_TOD"
    ],
    "OUTPUT\\core_summaries":[
        "ActiveTransport",
        "ActivityPattern",
        "AutomobileOwnership",
        "CommuteByEmploymentLocation",
        "CommuteByIncomeHousehold",
        "CommuteByIncomeJob",
        "JourneyToWork",
        "JourneyToWork_modes",
        "PerTripTravelTime",
        "TimeOfDay",
        "TimeOfDay_personsTouring",
        "TravelCost",
        "TripDistance",
        "VehicleMilesTraveled",
        "ODTravelTime_byModeTimeperiodIncome",
        "ActivityDurationSummary"
    ],
    "OUTPUT\\trn":[
        "trnline",
    ],
    "OUTPUT\\shapefile":[
        "network_links",
        # "network_links_withXY",
        # "network_trn_links",
        # "network_trn_links_long", # via shapefile_move_timeperiod_to_rows.py
        # "network_trn_route_links",
        "network_trn_lines"
    ],
    "OUTPUT\\emfac":[
        "emfac_summary",
    ],
    "OUTPUT\\offmodel":[
        "off_model_summary_withVMT",
        "off_model_tot_withVMT"
    ],
    "INPUT\\landuse":[
        "tazData",
    ],
    "OUTPUT\\logsums":
        ["subzone_logsums_for_BAUS",
    ]
}

# mapping based on 'run_set' column to location of model runs on M/L
RUN_SET_MODEL_PATHS = {
    'RTP_2025IP'    :'M:\\Application\\Model One\\RTP2025\\IncrementalProgress',
    'RTP2025'       :'M:\\Application\\Model One\\RTP2025\\Blueprint',
    'RTP_2025Sens'  :'M:\\Application\\Model One\\RTP2025\\SensitivityTests_CARB',
    'RTP_T12'       :'M:\\Application\\Model One\\RTP2025\\Blueprint',
    'IP'            :'M:\\Application\\Model One\\RTP2021\\IncrementalProgress',
    'RTP2021'       :'M:\\Application\\Model One\\RTP2021\\Blueprint',
    'DraftBlueprint':'M:\\Application\\Model One\\RTP2021\\IncrementalProgress',
    'FinalBlueprint':'M:\\Application\\Model One\\RTP2021\\Blueprint',
    'EIR'           :'M:\\Application\\Model One\\RTP2021\\Blueprint',
    'NGF'           :'L:\\Application\\Model_One\\NextGenFwys\\Scenarios',
    'NGF_Round2'    :'L:\\Application\\Model_One\\NextGenFwys_Round2\\Scenarios',
    'RTP2025_IP'    :'M:\\Application\\Model One\\RTP2025\\IncrementalProgress',
    'STIP2024'      :'M:\\Application\\Model One\\STIP2024',
    'STIP2026'      :'M:\\Application\\Model One\\STIP2026',
    'python_runner' :'M:\\Application\\Model One\\RTP2025\\python_runner_tests',
    'RTP2030StrategyEval': 'M:\\Application\\Model One\\RTP2030\\StrategyEvaluation',
    'TIP2027'       : 'M:\\Application\\Model One\\TIP2027\\Scenarios'
}


def ensure_network_shapefile(source_dir):
    output_dir = source_dir / "OUTPUT"
    shapefile_dir = output_dir / "shapefile"
    transit_links = shapefile_dir / "network_trn_links.shp"
    if transit_links.is_file():
        return

    network = output_dir / "avgload5period.net"
    linefile = source_dir / "INPUT" / "trn" / "transitLines.lin"
    if not linefile.is_file():
        linefile = source_dir / "trn" / "transitLines.lin"
    loadvol_dir = output_dir / "trn"
    for path in (network, linefile):
        if not path.is_file():
            raise FileNotFoundError(f"Required shapefile input does not exist: {path}")
    for period in ("EA", "AM", "MD", "PM", "EV"):
        if not any((loadvol_dir / f"trnlink{period}{suffix}.dbf").is_file()
                   for suffix in ("_ALLMSA", "")):
            raise FileNotFoundError(f"No loaded transit DBF for {period} in {loadvol_dir}")

    script = (pathlib.Path(__file__).parent / ".." / "cube-to-shapefile" / "cube_to_shapefile.py").resolve()
    command = [sys.executable, str(script), "--linefile", str(linefile),
               "--loadvol_dir", str(loadvol_dir)]
    crowding = output_dir / "metrics" / "transit_crowding_complete.csv"
    if crowding.is_file():
        command.extend(["--transit_crowding", str(crowding)])
    else:
        print(f"    Transit crowding file {crowding} does not exist; generating without it")
    command.append(str(network))
    shapefile_dir.mkdir(parents=True, exist_ok=True)
    print(f"    Generating shapefiles for {source_dir}")
    with tempfile.TemporaryDirectory(prefix=".cube_to_shapefile_", dir=shapefile_dir) as temporary_dir:
        generated_dir = pathlib.Path(temporary_dir)
        subprocess.run(command, cwd=generated_dir, check=True)
        generated_links = generated_dir / "network_trn_links.shp"
        for required_file in (generated_dir / "network_links.shp", generated_links):
            if not required_file.is_file():
                raise FileNotFoundError(f"Shapefile conversion did not create {required_file}")
        for generated_file in generated_dir.iterdir():
            if generated_file.is_file() and generated_file != generated_links:
                shutil.copy2(generated_file, shapefile_dir / generated_file.name)
        shutil.copy2(generated_links, transit_links)


def ensure_link_taz_correspondence(source_dir):
    shapefile_dir = source_dir / "OUTPUT" / "shapefile"
    output = shapefile_dir / "network_links_TAZ.csv"
    if output.is_file():
        return

    network_links = shapefile_dir / "network_links.shp"
    if not network_links.is_file():
        raise FileNotFoundError(f"Required link shapefile does not exist: {network_links}")

    script = (pathlib.Path(__file__).parent / ".." / "geographies" /
              "create_geography_overlays" / "correspond_link_to_TAZ.py").resolve()
    print(f"    Generating link-to-TAZ correspondence for {source_dir}")
    with tempfile.TemporaryDirectory(prefix=".link_to_taz_", dir=shapefile_dir) as temporary_dir:
        generated = pathlib.Path(temporary_dir) / "network_links_TAZ.csv"
        subprocess.run([sys.executable, str(script), str(network_links), str(generated)],
                       cwd=shapefile_dir, check=True)
        if not generated.is_file():
            raise FileNotFoundError(f"Link-to-TAZ conversion did not create {generated}")
        generated.rename(output)


OFFMODEL_MISSING_YEAR_EXIT_CODE = 3

if __name__ == '__main__':

    parser = argparse.ArgumentParser(description=USAGE, formatter_class=argparse.RawDescriptionHelpFormatter,)
    parser.add_argument("ModelRuns_xlsx", metavar="ModelRuns.xlsx", help="ModelRuns.xlsx")
    parser.add_argument("--dest_dir", help="Destination directory")
    parser.add_argument("--status_to_copy", help="Status values to copy")
    parser.add_argument("--run_set", help="Run sets to copy", nargs='+')
    parser.add_argument("--category", help="Category values to copy", nargs='+')
    parser.add_argument("--delete_other_run_files", help="Delete files related to other runs")
    parser.add_argument("--skip_offmodel_workbook_refresh", help="Skip refreshing off-model workbooks?", action="store_true")
    parser.add_argument("--force_emfac_postproc", help="Run emfac_postproc.py for all dirs?", action="store_true")

    # topsheet + scenario_metrics only option?
    my_args = parser.parse_args()

    model_runs_df = pandas.read_excel(my_args.ModelRuns_xlsx)
    print(f"Read {my_args.ModelRuns_xlsx}; head:\n{model_runs_df.head()}\ntail:\n{model_runs_df.tail()}")
    print(model_runs_df.dtypes)

    # expects columns: 'project','year','directory','run_set','category','urbansim_path','urbansim_runid','status'
    assert('run_set' in model_runs_df.columns)
    assert('status' in model_runs_df.columns)
    assert('directory' in model_runs_df.columns)
    if not my_args.skip_offmodel_workbook_refresh and 'run_offmodel' not in model_runs_df.columns:
        raise ValueError(f"{my_args.ModelRuns_xlsx} is missing the required run_offmodel column")

    if my_args.dest_dir is None:
        print("Enter destination directory: ", end="")
        my_args.dest_dir = input()
    assert(os.path.isdir(my_args.dest_dir))

    if my_args.status_to_copy is None:
        status_values_set = set(model_runs_df['status'].tolist())
        print(f"Which runs do you want to copy?  Found these options for status: {status_values_set}")
        print("Enter 'all' or a comma-delimited list: ", end="")
        status_to_copy = input()
        if status_to_copy=="all":
            my_args.status_to_copy = status_values_set
        else:
            my_args.status_to_copy = set(status_to_copy.split(","))
            
    # Convert single string to list if needed
    if not isinstance(my_args.status_to_copy, set):
        my_args.status_to_copy = [my_args.status_to_copy]

    # option to delete files
    if my_args.delete_other_run_files is None:
        print("Do you want to delete files related to any other runs? (y/n): ", end="")
        my_args.delete_other_run_files = input().lower()
    print(my_args)

    # create list of model run directories to copy
    directory_copy_df = model_runs_df.loc[model_runs_df['status'].isin(my_args.status_to_copy)]
    print(f"Filtered to {len(directory_copy_df)} runs with status in {my_args.status_to_copy}:\n{directory_copy_df}")
    # filter to given run_set if supplied
    if my_args.run_set:
        directory_copy_df = directory_copy_df.loc[directory_copy_df['run_set'].isin(my_args.run_set)]
        print(f"Filtered to {len(directory_copy_df)} runs with run_set in {my_args.run_set}\{directory_copy_df}")
    if my_args.category:
        directory_copy_df = directory_copy_df.loc[directory_copy_df['category'].isin(my_args.category)]

    directory_copy_list = directory_copy_df['directory'].tolist()
    # lower case these
    directory_copy_list = [dir.lower() for dir in directory_copy_list]
    print(f"{directory_copy_list=}")

    # copy files
    checked_offmodel_runs = set()
    skipped_offmodel_runs = set()
    for copy_dir in COPY_FILES.keys():
        print(f"Copying files for {copy_dir}")

        for copy_file in COPY_FILES[copy_dir]:

            if my_args.delete_other_run_files == "y":
                print(f"  Looking for other versions of output_file to delete: {copy_file}")

                # these are the files we're ok to delete
                # assume model run ID starts with 4-digit year
                potential_file_to_delete_re_str = r"^{}_(?P<run_id>\d\d\d\d_.+)\.{}$".format(
                    copy_file,
                    "csv" if copy_dir != "shapefile" else "(shp|shp.xml|cpg|dbf|prj|shx)")
                # print(potential_file_to_delete_re_str)
                potential_file_to_delete_re = re.compile(potential_file_to_delete_re_str)

                for potential_file_to_delete in os.listdir(my_args.dest_dir):
                    match = re.search(potential_file_to_delete_re, potential_file_to_delete)
                    if match == None: continue

                    # don't delete NTD files
                    if potential_file_to_delete.endswith("NTD.csv"): continue

                    if match.group('run_id').lower() not in directory_copy_list:
                        print(f"    => Deleting {potential_file_to_delete}")
                        os.remove(os.path.join(my_args.dest_dir, potential_file_to_delete))

            print(f"  Copying copy_file: {copy_file}")

            for model_run in directory_copy_df.itertuples():
                if model_run.run_set not in RUN_SET_MODEL_PATHS.keys():
                    print(f"    run_set value {model_run.run_set} not recognized; skipping")
                    continue

                source_dir = pathlib.Path(RUN_SET_MODEL_PATHS[model_run.run_set]) / model_run.directory
                if str.find(model_run.directory, "_16_seq") >=0:
                    source_dir = pathlib.Path(RUN_SET_MODEL_PATHS[model_run.run_set]) / "run_sequence_v16" / model_run.directory

                # TODO - don't commit following hack; it's just for reproducing NPA metrics
                if model_run.directory=="2035_TM161_FBP_NoProject_06":
                    source_dir =  pathlib.Path(RUN_SET_MODEL_PATHS[model_run.run_set]) / "Archive_FBP" / model_run.directory

                if not source_dir.exists():
                    print(f"    Source dir {source_dir} does not exist -- skipping")
                    continue

                if (copy_dir == "OUTPUT\\offmodel" and
                        not my_args.skip_offmodel_workbook_refresh and
                        source_dir not in checked_offmodel_runs):
                    offmodel_value = model_run.run_offmodel
                    if pandas.isna(offmodel_value) or (isinstance(offmodel_value, str) and not offmodel_value.strip()):
                        print(f"    No run_offmodel value for {source_dir}; skipping off-model refresh")
                    else:
                        offmodel_script = (pathlib.Path(__file__).parent /
                                           "../RTP/Emissions/Off Model Calculators/extract_offmodel_results.py").resolve()
                        print(f"    Extracting off-model results for {source_dir}")
                        try:
                            subprocess.run([sys.executable, str(offmodel_script), "--signal-missing-results",
                                            "--run-directory", str(source_dir)], check=True)
                        except subprocess.CalledProcessError as error:
                            if error.returncode != OFFMODEL_MISSING_YEAR_EXIT_CODE:
                                raise
                            print(f"    No off-model results for the model year in {source_dir}; skipping")
                            skipped_offmodel_runs.add(source_dir)
                    checked_offmodel_runs.add(source_dir)

                if copy_dir == "OUTPUT\\offmodel" and source_dir in skipped_offmodel_runs:
                    continue

                file_suffix_list = ["csv"]
                if copy_dir.endswith("shapefile"):
                    file_suffix_list = ["shp", "shp.xml", "cpg", "dbf", "prj", "shx"]
                
                for file_suffix in file_suffix_list:
                    source_file =  source_dir / copy_dir / f"{copy_file}.{file_suffix}"
                    dest_file = pathlib.Path(my_args.dest_dir) / f"{copy_file}_{model_run.directory}.{file_suffix}"
                    # skip if it exists already
                    if os.path.isfile(dest_file):
                        print(f"    Destination file {dest_file} exists -- skipping")
                        continue

                    # if emfac_summary then generate this, since EMFAC is manual
                    if copy_file == "emfac_summary":
                        # if it was requested for all runs *or* if the file isn't there
                        if (my_args.force_emfac_postproc) or not os.path.isfile(source_file):
                            dirname = pathlib.Path(__file__).parent
                            emfac_summary_script = dirname / "../../model-files/scripts/emfac/emfac_postproc.py"
                            emfac_summary_script = emfac_summary_script.resolve()
                            print(f"Running {emfac_summary_script=} {source_dir=}")
                            subprocess.run(["python", emfac_summary_script], cwd=source_dir)

                    # skip if source file doesn't exist
                    if not os.path.isfile(source_file):
                        print(f"   Source file {source_file} does not exist -- skipping")
                        continue

                    # log it
                    print(f"    Copying {source_file}")
                    print(f"      => {dest_file}")
                    shutil.copyfile(source_file, dest_file)

    print("Complete")
