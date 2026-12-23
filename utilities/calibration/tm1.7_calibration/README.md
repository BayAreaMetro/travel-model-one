# TM1.7 Calibration Report

A [Quarto book](https://quarto.org/docs/books/) documenting the calibration and
validation of the Travel Model 1.7 (TM1.7). The report will include the updates to
TM1.7 and document the methodology and targets for calibrating and validating the model.

**Important Note: This is separate from the parent folder, FMS-Notebook-Hub and users need to render the report in the correct folder**

## Structure

<pre>
tm1.7_calibration/
├── <a href="./_quarto.yml">_quarto.yml</a>          # Quarto book config (chapters, formats, execution)
├── <a href="./index.qmd">index.qmd</a>            # Book landing page
├── <a href="./references.bib">references.bib</a>       # Bibliography
├── <a href="./environment.yaml">environment.yaml</a>     # Conda environment definition
├── <a href="./pyproject.toml">pyproject.toml</a>       # uv project/workspace definition (alternative to conda)
├── <a href="./uv.lock">uv.lock</a>              # uv lock file (generated, pinned dependency versions)
├── .env                 # Local secrets (CENSUS_KEY) — git-ignored, not committed
├── <a href="./chapter">chapter/</a>             # Report chapters (.qmd)
│   ├── <a href="./chapter/01-intro.qmd">01-intro.qmd</a>
│   ├── <a href="./chapter/02-calibration.qmd">02-calibration.qmd</a>
│   ├── <a href="./chapter/03-validation.qmd">03-validation.qmd</a>
│   ├── <a href="./chapter/04-summary.qmd">04-summary.qmd</a>
│   ├── <a href="./chapter/references.qmd">references.qmd</a>
│   ├── <a href="./chapter/_02_uwsl.qmd">_02_uwsl.qmd</a>          # Helper: Usual Work & School Location subsection
│   ├── <a href="./chapter/_02_auto_ownership.qmd">_02_auto_ownership.qmd</a> # Helper: Automobile Ownership subsection
│   └── <a href="./chapter/_02_cdap.qmd">_02_cdap.qmd</a>          # Helper: Coordinated Daily Activity Pattern subsection
├── <a href="./calib_report">calib_report/</a>        # Installable Python package with report helpers
│   ├── <a href="./calib_report/data">data/</a>            # Data-fetching / cleaning modules (e.g. auto_ownership.py)
│   ├── <a href="./calib_report/tables.py">tables.py</a>        # Table formatting helpers
│   ├── <a href="./calib_report/figures.py">figures.py</a>       # Figure helpers
│   └── <a href="./calib_report/pyproject.toml">pyproject.toml</a>   # Package metadata
├── _book/               # Rendered output (generated)
└── _freeze/             # Quarto freeze cache (generated)
</pre>

## Setup

Two equivalent ways to set up the Python environment are supported: **conda**
(original) or **uv** (alternative, faster). Pick one.

### Option A: conda

1. Create the conda environment (installs `calib_report` in editable mode):

   ```powershell
   conda env create -f environment.yaml
   conda activate tm1_calibration_doc
   ```

### Option B: uv

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if you
   don't already have it.

2. From this folder, create the virtual environment and install the locked
   dependencies (including `calib_report` in editable mode, via the
   `pyproject.toml`/`uv.lock` workspace):

   ```powershell
   uv sync
   ```

   This creates a local `.venv/` (git-ignored) with the versions pinned in
   `uv.lock`. Re-run `uv sync` any time `pyproject.toml` or `uv.lock` changes.

3. Register a Jupyter kernel named `tm1_calibration_doc` so Quarto (which
   references that kernel name in `_quarto.yml`) can find the uv environment:

   ```powershell
   uv run python -m ipykernel install --user --name tm1_calibration_doc --display-name "tm1_calibration_doc (uv)"
   ```

4. Prefix Quarto/CLI commands with `uv run` (e.g. `uv run quarto render`), or
   activate the venv first (`.venv\Scripts\activate`) and run commands
   normally.

If you change the dependencies in `pyproject.toml` (or in
`calib_report/pyproject.toml`), regenerate the lock file with:

```powershell
uv lock
```

### Census API key (both options)

Add your Census API key to a local `.env` file in this folder:

```text
CENSUS_KEY=your_actual_key_here
```

The key is read via `python-dotenv` in `calib_report`. `.env` is git-ignored
and must never be committed.

### PDF rendering (both options)

Install PDF Engine, TinyTex, for PDF rendering:

```text
quarto install tinytex
```

## Rendering the report

With conda (environment activated):

```powershell
quarto install tinytex
quarto render
```

With uv:

```powershell
quarto install tinytex
uv run quarto render
```

Output is written to `_book/`. To preview with live reload, replace `render`
with `preview` in either command above.

## The `calib_report` package

`calib_report` is a local package that holds reusable code for the report,
installed in editable mode either via `-e .` in `environment.yaml` (conda) or
as a `uv.lock`-pinned workspace member declared in `pyproject.toml` (uv):

- `calib_report.data.*` — fetch and clean source data (Census/ACS, etc.).
- `calib_report.tables` — format DataFrames for Markdown/Quarto display.
- `calib_report.figures` — build charts used in the chapters.

Chapters import from this package so the notebooks stay focused on narrative.

## Helper (include) `.qmd` files

Some chapters are split into smaller, self-contained `.qmd` files that are
pulled in as subsections. These helper files are named with a leading
underscore (e.g. `_02_uwsl.qmd`) so that Quarto treats them as **includes
only** and does not render them as standalone pages or list them in the book
navigation.

A parent chapter defines the section heading and then embeds the helper file
with the [`include` shortcode](https://quarto.org/docs/authoring/includes.html):

```markdown
### Usual Work and School Location Choice
{{< include _02_uwsl.qmd >}}

### Automobile Ownership
{{< include _02_auto_ownership.qmd >}}
```

Current helper files (all live in `chapter/` alongside their parent):

| Helper file | Parent chapter | Subsection |
| --- | --- | --- |
| `_02_uwsl.qmd` | `02-calibration.qmd` | Usual Work and School Location Choice |
| `_02_auto_ownership.qmd` | `02-calibration.qmd` | Automobile Ownership |
| `_02_cdap.qmd` | `02-calibration.qmd` | Coordinated Daily Activity Pattern |

**Conventions**

- Prefix helper files with `_` so Quarto skips them during standalone rendering.
- Name them `_<chapter-number>_<topic>.qmd` to make the parent chapter obvious.
- Do **not** add helper files to the `chapters:` list in `_quarto.yml`; they are
  only referenced through `{{< include >}}`.
- Start headings inside a helper at the level the parent expects (the parent
  supplies the enclosing `###` heading, so helper content usually begins at
  `####` or with body text).
- Keep the include path relative to the parent chapter's folder (`chapter/`).
