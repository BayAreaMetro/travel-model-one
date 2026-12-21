import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def create_line_plot(dataframes, x, y, labels=None, ax=None, title=None,
                        xlabel=None, ylabel=None, xlabel_format=None, 
                        ylabel_format=None, xlim=None, ylim=None,
                         **scatter_kwargs):
    """Plot multiple dataframes on the same axis as a scatter plot.

    Args:
        dataframes : pandas.DataFrame or sequence of pandas.DataFrame
            A single dataframe or a list/tuple of dataframes to plot. Each
            dataframe is drawn as a separate scatter series.
        x, y : str
            Column names to use for the x and y axes. Each dataframe must
            contain these columns.
        labels : sequence of str, optional
            Legend labels for each dataframe. If omitted, series are labeled
            "series 1", "series 2", etc.
        ax : matplotlib.axes.Axes, optional
            Existing axes to draw on. A new figure/axes is created if not given.
        title, xlabel, ylabel : str, optional
            Plot title and axis labels. Axis labels default to the column names.
        xlabel_format, ylabel_format: str, optional
            Python formatting for the axis labels. Format defaults to the dataframe formatting
        xlim, ylim: list, optional
            A list/tuple setting the minimum and maximum limit for the axis.
        **plot_kwargs
            Additional keyword arguments forwarded to ``ax.plot``.

    Returns:
        matplotlib.axes.Axes
            The axes containing the scatter plot.
    """
    # Normalize a single dataframe into a list.
    if not isinstance(dataframes, (list, tuple)):
        dataframes = [dataframes]

    if labels is None:
        labels = [f"series {i + 1}" for i in range(len(dataframes))]
    elif len(labels) != len(dataframes):
        raise ValueError("labels must have the same length as dataframes")

    if ax is None:
        _, ax = plt.subplots()

    for df, label in zip(dataframes, labels):
        ax.plot(df[x], df[y], label=label, **scatter_kwargs)

    ax.set_xlabel(xlabel if xlabel is not None else x)
    ax.set_ylabel(ylabel if ylabel is not None else y)
    if title is not None:
        ax.set_title(title)
    ax.legend()

    if xlabel_format is not None:
        ax.xaxis.set_major_formatter(xlabel_format)
    if ylabel_format is not None:
        ax.yaxis.set_major_formatter(ylabel_format)

    if xlim is not None:
        ax.set_xlim(xmin=xlim[0], xmax=xlim[1])
    if ylim is not None:
        ax.set_ylim(ymin=ylim[0], ymax=ylim[1])

    return ax

def create_bar_plot(dataframes):
    """Plot multiple dataframes in a bar plot"""


def create_stacked_bar_plot(dataframes, x, columns, labels=None,
                            category_labels=None, colors=None, normalize=False,
                            orientation="vertical", ax=None, figsize=None,
                            title=None, xlabel=None, ylabel=None,
                            value_format=None, 
                            show_values = False,
                            label_format = None,
                            min_label_value = 0.03,
                            label_color = "white",
                            dataset_gap = 0.08,
                            value_label_fontsize=8,
                            **bar_kwargs):
    """Plot wide-format data as stacked bars, optionally grouped by dataset.

    Args:
        dataframes: A dataframe or list/tuple of dataframes. Multiple frames
            must have identical, unique values in column x in the same order.
        x: Column containing the group labels, such as county names.
        columns: Ordered sequence of numeric columns to stack. Do not include
            a total column, since it would be counted as another category.
        labels: Dataset labels, required when plotting multiple dataframes.
            Labels appear beside each bar's group name.
        category_labels: Legend labels matching columns, defaulting to columns.
        colors: Optional sequence of colors matching columns. Category colors
            are consistent across datasets.
        normalize: Divide each bar by its total to show shares from 0 to 1.
            All-zero rows remain zero. Input dataframes are not modified.
        orientation: Either "vertical" (default) or "horizontal".
        ax: Existing Matplotlib axes; a new figure is created if omitted.
        figsize: Figure size in inches, used only when creating new axes.
        title, xlabel, ylabel: Optional title and axis labels.
        value_format: Matplotlib format string for the numeric axis, such as
            "{x:,.0f}". Normalized bars default to "{x:.0%}".
        label_color: One color for all value labels, or a sequence with one
            color per category.
        value_label_fontsize: Font size for values inside the stacked bars.
        **bar_kwargs: Additional arguments for ax.bar or ax.barh, such as
            edgecolor and alpha. Bar positions and thickness are controlled
            by this function.

    Returns:
        matplotlib.axes.Axes: Axes containing the stacked bars.

    Raises:
        ValueError: For empty inputs, inconsistent labels or groups, invalid
            orientation, or non-finite or negative category values.
        KeyError: If a required column is missing.
    """
    if not isinstance(dataframes, (list, tuple)):
        dataframes = [dataframes]

    columns = list(columns)

    # Validation before running
    if not dataframes or not columns or any(df.empty for df in dataframes):
        raise ValueError("dataframes and columns must not be empty")
    if orientation not in {"vertical", "horizontal"}:
        raise ValueError("orientation must be 'vertical' or 'horizontal'")
    if labels is None:
        if len(dataframes) > 1:
            raise ValueError("labels are required for multiple dataframes")
    elif len(labels) != len(dataframes):
        raise ValueError("labels must have the same length as dataframes")
    if category_labels is None:
        category_labels = columns
    elif len(category_labels) != len(columns):
        raise ValueError("category_labels must have the same length as columns")
    if isinstance(label_color, str):
        label_colors = [label_color] * len(columns)
    else:
        label_colors = list(label_color)
        if len(label_colors) != len(columns):
            raise ValueError("label_color must have the same length as columns")
    if colors is not None and len(colors) != len(columns):
        raise ValueError("colors must have the same length as columns")


    groups = dataframes[0][x].reset_index(drop=True)
    if groups.isna().any() or groups.duplicated().any():
        raise ValueError("group labels must be non-null and unique")

    values_by_dataset = []
    for df in dataframes:
        if not df[x].reset_index(drop=True).equals(groups):
            raise ValueError("dataframes must have identical groups in the same order")
        values = df[columns].apply(pd.to_numeric, errors="raise").to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("category values must be finite and non-negative")
        if normalize:
            totals = values.sum(axis=1, keepdims=True)
            values = np.divide(values, totals, out=np.zeros_like(values), where=totals != 0)
        values_by_dataset.append(values)

    if ax is None:
        _, ax = plt.subplots(figsize=figsize)
    if colors is None:
        palette = plt.rcParams["axes.prop_cycle"].by_key()["color"]
        colors = [palette[index % len(palette)] for index in range(len(columns))]
    
    slot_width = 0.8 / len(dataframes)
    if not 0 <= dataset_gap < slot_width:
        raise ValueError("dataset_gap must be non-negative and smaller than slot_width")

    thickness = slot_width - dataset_gap if len(dataframes) > 1 else slot_width
    label_format = label_format or (".1%" if normalize else ",.0f")

    tick_positions = []
    tick_labels = []
    for dataset_index, values in enumerate(values_by_dataset):
        positions = (np.arange(len(groups)) - 0.4
                     + slot_width * (dataset_index + 0.5))
        baseline = np.zeros(len(groups))
        for category_index, category_label in enumerate(category_labels):
            options = dict(bar_kwargs)
            options.update(color=colors[category_index],
                           label=category_label if dataset_index == 0 else "_nolegend_")
            if orientation == "vertical":
                ax.bar(positions, values[:, category_index], width=thickness,
                       bottom=baseline, **options)
            else:
                ax.barh(positions, values[:, category_index], height=thickness,
                        left=baseline, **options)

            # Add label
            if show_values:
                for position, value, start in zip(
                    positions, values[:, category_index], baseline
                ):
                    if value <= 0 or value < min_label_value:
                        continue

                    center = start + value / 2
                    text_x, text_y = (
                        (position, center)
                        if orientation == "vertical"
                        else (center, position)
                    )
                    ax.text(
                        text_x,
                        text_y,
                        format(value, label_format),
                        ha="center",
                        va="center",
                        fontsize=value_label_fontsize,
                        color=label_colors[category_index],
                        fontweight="bold",
                    )

            baseline += values[:, category_index]
        tick_positions.extend(positions)
        tick_labels.extend(
            str(group) if labels is None else f"{group}\n{labels[dataset_index]}"
            for group in groups
        )

    group_axis = ax.xaxis if orientation == "vertical" else ax.yaxis
    value_axis = ax.yaxis if orientation == "vertical" else ax.xaxis
    group_axis.set_ticks(tick_positions, labels=tick_labels)
    value_label = "Share" if normalize else "Value"
    ax.set_xlabel(xlabel if xlabel is not None else (x if orientation == "vertical" else value_label))
    ax.set_ylabel(ylabel if ylabel is not None else (value_label if orientation == "vertical" else x))
    if value_format is None and normalize:
        value_format = "{x:.0%}"
    if value_format is not None:
        value_axis.set_major_formatter(value_format)
    if title is not None:
        ax.set_title(title)
    ax.legend()
    return ax


from matplotlib.ticker import PercentFormatter


# def create_stacked_bar_plot2(dataframes, x, columns, labels=None,
#                             category_labels=None, colors=None, normalize=False,
#                             horizontal=False, figsize=None, title=None,
#                             xlabel=None, ylabel=None):
#     """Plot wide-format dataframes as stacked bars, grouped side by side.

#     Each dataframe needs the same rows in the same order, with group names in
#     column ``x`` and one numeric column per stacked category in ``columns``.
#     Returns the Matplotlib Axes.
#     """
#     if isinstance(dataframes, pd.DataFrame):
#         dataframes = [dataframes]
#     labels = labels or [None] * len(dataframes)
#     category_labels = category_labels or columns
#     thickness = 0.8 / len(dataframes)
#     draw, size, start = (ax_barh, "height", "left") if horizontal else (ax_bar, "width", "bottom")

#     _, ax = plt.subplots(figsize=figsize)
#     draw = ax.barh if horizontal else ax.bar
#     size, start = ("height", "left") if horizontal else ("width", "bottom")
#     ticks, tick_labels = [], []

#     for i, (df, label) in enumerate(zip(dataframes, labels)):
#         values = df[columns].astype(float)
#         if normalize:
#             values = values.div(values.sum(axis=1), axis=0).fillna(0)
#         positions = np.arange(len(df)) - 0.4 + thickness * (i + 0.5)
#         base = np.zeros(len(df))
#         for j, column in enumerate(columns):
#             draw(positions, values[column], **{size: thickness, start: base},
#                  color=colors[j] if colors else None,
#                  label=category_labels[j] if i == 0 else None)
#             base += values[column].to_numpy()
#         ticks.extend(positions)
#         tick_labels.extend(f"{g}\n{label}" if label else str(g) for g in df[x])

#     (ax.set_yticks if horizontal else ax.set_xticks)(ticks, tick_labels)
#     if normalize:
#         (ax.xaxis if horizontal else ax.yaxis).set_major_formatter(PercentFormatter(1))
#     ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
#     ax.legend()
#     return ax