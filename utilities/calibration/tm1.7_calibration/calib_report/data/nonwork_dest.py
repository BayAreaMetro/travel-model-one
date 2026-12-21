# %%
import pandas as pd
from calib_report import tables, figures, config
from matplotlib.ticker import PercentFormatter

CHTS_PURPOSE_MAP = {
    "escort": ["esco"],
    "maintenance": ["imain", "jmain"],
    "discretionary":[ "idisc", "jdisc"],
    "atwork": ["atwork"]
}

def _as_purpose_list(purpose: str | list[str]) -> list[str]:
    purposes = [purpose] if isinstance(purpose, str) else list(purpose)
    if not purposes:
        raise ValueError("At least one purpose must be provided.")
    return list(dict.fromkeys(purposes))


def load_chts_tlfd(file: str, purpose: str | list[str]) -> pd.DataFrame:
    """Load CHTS counts summed across the requested purposes by distance bin."""
    df = pd.read_csv(file)

    # Standardize distance bin column if unnamed
    if "distbin" not in df.columns:
        if "Unnamed: 0" in df.columns:
            df = df.rename(columns = {"Unnamed: 0": "distbin"})
        else:
            df["distbin"] = range(1, len(df) + 1)

    source_cols = list(dict.fromkeys(
        source_col
        for selected_purpose in _as_purpose_list(purpose)
        for source_col in CHTS_PURPOSE_MAP.get(selected_purpose, [selected_purpose])
    ))

    result = df[["distbin"]].copy()
    result["count"] = df[source_cols].sum(axis=1)

    return result


def format_distance_freq(file, purpose: str | list[str], chts_source: bool = False):
    """Format a Tour Length Frequency Distribution file into shares by distance bin.
    
    Reads a TLFD CSV that has a ``distbin`` column and one column of counts per
    non-mandatory purpose, then converts the total counts into a share of
    the overall distribution (each ``distbin``'s fraction of all tours).

    Parameters
    ----------
        file: Path to the TLFD CSV.
        purpose: Non-mandatory purpose or list of purposes to combine.
        source: Data source of the file; specified for CHTS
            
    Returns
    ----------
        pandas.DataFrame: Columns ``distbin`` and ``share``, where ``share`` sums to 1.
    """
    if chts_source:
        df = load_chts_tlfd(file, purpose)
        counts = df["count"]
    else:
        purpose_columns = _as_purpose_list(purpose)
        usecols = ["distbin", *purpose_columns]
        df = pd.read_csv(file, usecols=usecols)
        counts = df[purpose_columns].sum(axis=1)

    out = df[["distbin"]].copy()
    out["share"] = tables.to_shares(counts)

    return out

# def plot_tlfd(observed_file, 
#               ylabel, 
#               observed_label="Observed", 
#               additional_file=None, 
#               additional_label="Modeled", 
#               ax=None):
#     """Plot one or two distance-frequency distributions as shares.

#     Each input file is converted from counts by distance bins to shares of the
#     total distribution before plotting. The observed distribution is plotted
#     first, followed optionally by a second distribution for comparison.

#     Parameters
#     ----------
#         observed_file: path-like
#             Path to the observed TLFD CSV file. The file must contain a 
#             ``distbin`` column and either a ``Total`` column or numeric count
#             columns that can be summed across rows.

#         ylabel: str
#             Label for the y-axis. Defaults to ``"Observed"`` when not specified

#         observed_label: str, default = "Observed"
#             Legend label for the first, observed distribution.

#         additional_file: path-like, optional
#             Path to an optional second TLFD CSV file to plot

#         additional_label: str, optional
#             Legend label for the second series. Defaults to ``"Modeled"`` when ``additional_file`` 
#             is provided and ``file_label`` is not specified

#         ax: matplotlib.axes.Axes, optional 
#             Existing axes on which to draw the plot. If not provided, a new figure
#             and axes are created

#     Returns
#     ----------
#         matplotlib.axes.Axes: the axes containing the plot
#     """

#     dataframes = [format_distance_freq(observed_file)]
#     labels = [observed_label]

#     if additional_file is not None:
#         dataframes.append(format_distance_freq(additional_file))
#         labels.append(additional_label)

#     return figures.create_line_plot(
#         dataframes=dataframes,
#         x="distbin",
#         y="share",
#         labels=labels,
#         xlabel="Distance (miles)",
#         ylabel=ylabel,
#         ylabel_format=PercentFormatter(1.0),
#         linestyle="-",
#         marker="o",
#         ax=ax,
#     )

def plot_tlfd(
        observed_file, 
        purpose,  
        ylabel, 
        observed_label="Observed", 
        additional_file=None, 
        additional_purpose=None,
        additional_label="Modeled", 
        chts_source: bool = False,
        additional_first: bool = False,
        ax=None,
        title=None):
    """Plot observed and optional comparison tour-length frequency distributions.

    Each input file is converted to shares by distance bin before plotting. When
    ``chts_source`` is true, the optional comparison file is read in CHTS format.

    Parameters
    ----------
    observed_file : path-like
        Path to the observed TLFD CSV. It must contain ``distbin`` and a column
        matching ``purpose``.
    purpose : str or list[str]
    Non-mandatory tour purpose(s) used for the observed distribution and,
    by default, the comparison distribution.
    ylabel : str
        Label for the y-axis.
    observed_label : str, default="Observed"
        Legend label for the observed distribution.
    additional_file : path-like, optional
        Path to a second TLFD CSV to plot for comparison.
    additional_purpose : str or list[str], optional
        Purpose(s) to combine for the comparison file. Defaults to ``purpose``.
    additional_label : str, default="Modeled"
        Legend label for the comparison distribution.
    chts_source : bool, default=False
        Whether ``additional_file`` uses the CHTS schema.
    additional_first: bool, default=False
        Whether ```additional_file``` is plot first on the chart
    ax : matplotlib.axes.Axes, optional
        Axes on which to draw the plot. If omitted, the plotting helper creates
        axes.
    title : str, optional
        Plot title.

    Returns
    ----------
    matplotlib.axes.Axes
        The axes containing the plotted distribution(s).
    """


    dataframes = [format_distance_freq(observed_file, purpose)]
    labels = [observed_label]

    if additional_file is not None:
        if additional_purpose is None:
            additional_purpose = purpose
        if additional_first:
            dataframes.insert(0, format_distance_freq(additional_file, additional_purpose, chts_source=chts_source))
            labels.insert(0, additional_label)
        else:
            dataframes.append(format_distance_freq(additional_file, additional_purpose, chts_source=chts_source))
            labels.append(additional_label)

    return figures.create_line_plot(
        dataframes=dataframes,
        x="distbin",
        y="share",
        labels=labels,
        xlabel="Distance (miles)",
        ylabel=ylabel,
        ylabel_format="{x:.1%}",
        linestyle="-",
        marker="o",
        ax=ax,
        title=title
    )
