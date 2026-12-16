# Undergrad Program Explorer

An interactive dashboard that helps prospective students compare U.S. colleges and bachelor's degree programs side by side: what they cost, where they are, what they teach, and what graduates go on to earn.

![App Screenshot](Screenshots/Dash.png)
![App Screenshot](Screenshots/Program%20Selector.png)
![App Screenshot](Screenshots/Sort%20Options.png)
![App Screenshot](Screenshots/Too%20Many%20To%20Show.png)

---

## Table of Contents

1. [Overview](#overview)
2. [Research Questions](#research-questions)
3. [Dashboard Features](#dashboard-features)
4. [Data Source](#data-source)
5. [Architecture](#architecture)
6. [Running the Dashboard Locally](#running-the-dashboard-locally)
7. [Running in Google Colab](#running-in-google-colab)
8. [Configuration](#configuration)
9. [Project Structure](#project-structure)
10. [Limitations](#limitations)
11. [Acknowledgments](#acknowledgments)

---

## Overview

Choosing a college means weighing several things at once: the price of tuition, whether in-state or out-of-state rates apply, where the school is, which programs it offers, and whether those programs lead to well-paying jobs. That information is public, but it is spread across many pages and hard to compare.

**Undergrad Program Explorer** pulls this data from the U.S. Department of Education's **College Scorecard API**, cleans it with **Pandas**, stores it in a **SQLite** database, and presents it in an interactive **Dash / Plotly** dashboard. Users filter schools by state, pick the schools and programs they care about, and see tuition, location and expected earnings together, so they can spot the options with the best balance of cost and payoff.

---

## Research Questions

**Primary question**

> How can prospective students analyze and compare undergraduate schools and programs by tuition cost, program offerings, location and potential earnings, to find the best-balanced choices?

**Supporting questions the dashboard is designed to answer**

1. **Cost:** How does tuition compare across schools, and how much more do out-of-state students pay?
2. **Location:** Where are the schools being considered, and how does cost vary by region?
3. **Programs:** Which programs do the shortlisted schools offer, and how widely available is each one?
4. **Earnings:** What do graduates of each program typically earn?
5. **Value:** Which programs offer high earnings relative to the tuition at the schools that offer them ("high pay, lower cost"), and which do not?

---

## Dashboard Features

| Panel | What it shows |
|---|---|
| **Filters** | State checklist, an "only schools with tuition listed" filter, and a Programs dropdown showing each program's median earnings (sortable by name or earnings). |
| **Schools** | Every school in the chosen states with a checkbox, address, degree type, website and net price calculator links, and tuition. Sortable by name or state, with letter / state dividers. School names are abbreviated for readability (hover for the full name). |
| **Shuffle** | One click (and every page load) picks 15 random schools from different states with a mix of tuition types, plus 15 programs spread across the earnings range. |
| **Tuition chart** | Stacked bars per checked school: in-state tuition, the extra out-of-state cost on top, or a single bar when both prices are the same. |
| **Map** | Checked schools on a U.S. map, colored from cheaper to more expensive. |
| **Salary vs. tuition** | Bubble chart of selected programs: average tuition (x) against median earnings (y). Bubble size = how many checked schools offer the program; color = salary ÷ tuition ("value for money"). Quadrant lines mark high/low pay and cost. |

---

## Data Source

### College Scorecard API

The [College Scorecard](https://collegescorecard.ed.gov/data/) is published by the U.S. Department of Education. It covers institution-level data (location, cost, degrees) and field-of-study data (programs and graduate earnings).

| Item | Value |
|---|---|
| **Endpoint** | `GET https://api.data.gov/ed/collegescorecard/v1/schools.json` |
| **Authentication** | `api_key` query parameter. Free key from [api.data.gov/signup](https://api.data.gov/signup/). |
| **Rate limits** | Personal key: 1,000 requests per hour. `DEMO_KEY`: 30 requests per hour and 50 per day per IP address. |
| **Response format** | JSON: `metadata.total` (number of matching schools) and `results` (one object per school). |
| **Paging** | `_page` (0-based) and `_per_page` (maximum 100). |
| **Field selection** | `_fields`: comma-separated list of the fields to return. |

### Filters applied

| Parameter | Value | Meaning |
|---|---|---|
| `school.degrees_awarded.predominant` | `3` | Schools that predominantly award bachelor's degrees |
| `latest.programs.cip_4_digit.credential.level` | `3` | Schools with at least one bachelor's-level program |

### Fields requested

| API field | Used for |
|---|---|
| `id` | Unique school ID (primary key) |
| `school.name`, `school.city`, `school.state`, `school.zip` | Name and address |
| `school.school_url`, `school.price_calculator_url` | Website and net price calculator links |
| `school.degrees_awarded.predominant` | Predominant degree type |
| `location.lat`, `location.lon` | Map position |
| `latest.cost.tuition.in_state`, `latest.cost.tuition.out_of_state` | Tuition |
| `latest.programs.cip_4_digit` | Programs offered (4-digit CIP code level), each with its credential level and graduate earnings |

### How earnings are taken

Each program in `latest.programs.cip_4_digit` carries earnings for several follow-up cohorts. The ingestion code uses the **overall median earnings** from the first cohort that has a value, in this order: 3-year, 4-year, 1-year, 2-year, 5-year, 7-year. Only bachelor's-level programs (credential level 3) are kept. Earnings for the same program across schools are **averaged** into one value per program.

### Sampling

Rather than downloading every school, `ingest_random()` takes a **random sample** so each run explores different schools:

- The full result list is split into `n_pages` equal slices and one random page is taken from each slice, spreading the sample across the list (and so across many states).
- The seed is printed on every run; pass it back (`seed=...`) to reproduce a sample.
- The defaults, 5 pages of 25 schools, give about 125 schools for 6 API requests.

---

## Architecture

```
┌──────────────────────┐    ┌──────────────────────┐    ┌──────────────────────┐    ┌──────────────────────┐
│ 1. College Scorecard │    │ 2. Pandas            │    │ 3. SQLite            │    │ 4. Dash + Plotly     │
│    API               │───▶│    ingest + clean    │───▶│    colleges.db       │───▶│    dashboard         │
│ schools.json (JSON)  │    │    3 DataFrames      │    │    3 tables          │    │    SQL per callback  │
└──────────────────────┘    └──────────────────────┘    └──────────────────────┘    └──────────────────────┘
```

### 1. Ingestion (API → Pandas)

`ingest_random()` requests randomly chosen pages from the API (with retries and a 0.5-second pause between requests) and flattens the nested JSON into three DataFrames from the **same set of schools**:

| DataFrame | One row per | Columns |
|---|---|---|
| `df_raw` | school | ID, name, city, state, ZIP, URLs, predominant degree, latitude, longitude, tuition |
| `df_programs` | school × program | ID, institution name, program name, credential level |
| `df_earnings` | program | program name, credential level, median earnings (averaged across schools) |

### 2. Cleaning & transformation (Pandas)

Small, single-purpose cleaner functions are applied column by column to produce `df_raw_clean`, `df_programs_clean` and `df_earnings_clean`:

| Function | What it does |
|---|---|
| `clean_str` | Trims whitespace; empty → `None` |
| `clean_state` | Two-letter uppercase state code |
| `clean_zip_code` | 5-digit ZIP (drops the "+4" part) |
| `clean_url` | Removes `http(s)://`, `www.` and trailing slashes; lowercase |
| `clean_float` / `clean_money` | Safe numeric conversion; money is rounded to whole dollars |
| `clean_degree` | Degree code → readable label (for example 3 → "Bachelor's Degree") |
| `clean_and_set_loc` | Validates latitude/longitude ranges and builds a `"lat,lon"` string or an error message |

Program names also have trailing periods removed so that program and earnings names match exactly.

### 3. Storage (Pandas → SQLite)

The cleaned DataFrames are loaded into `colleges.db` with `DataFrame.to_sql()`. Tables are dropped and recreated on each build.

```
School_Data                         Program_Data                      Earnings_Data
─────────────────────────────       ───────────────────────────       ──────────────────────────
id                  INTEGER PK ◀─── id               INTEGER FK       program_name   TEXT PK
institution_name    TEXT            institution_name TEXT       ┌───▶ credential_level TEXT
city, state, zip_code TEXT          program_name     TEXT ──────┘     median_earnings REAL
homepage_url        TEXT            credential_level TEXT
net_price_calculator_url TEXT
predominant_degree  TEXT
latitude, longitude REAL
location            TEXT
tuition_in_state    REAL
tuition_out_of_state REAL
```

- `Program_Data.id` → `School_Data.id`: which schools offer which programs.
- `Program_Data.program_name` → `Earnings_Data.program_name`: the earnings for each program.

### 4. Presentation (SQLite → Dash)

The dashboard does **not** keep the data in memory. Each callback runs a small parameterized SQL query against `colleges.db` (via `pd.read_sql_query`) for just what it needs, so every view reflects the database.

```
States + tuition filter ──▶ School list (one checkbox per school)
                                   │
                         checked schools (dcc.Store "selection")
                   ┌───────────────┼──────────────────┬─────────────────┐
                   ▼               ▼                  ▼                 ▼
          Programs dropdown   Tuition bar chart      Map        Salary vs. tuition
                   │                                                    ▲
                   └──────────── selected programs ─────────────────────┘
```

The page layout is built by a function (`serve_layout`), so every page load starts with a fresh Shuffle.

---

## Running the Dashboard Locally

### Prerequisites

- **Python 3.10 or newer**
- **Jupyter** (Notebook or JupyterLab), or an editor that runs `.ipynb` files such as VS Code
- A free **College Scorecard API key** from [api.data.gov/signup](https://api.data.gov/signup/). `DEMO_KEY` also works for a few runs.

### Step 1: Get the project

Download or clone the project folder containing `Final_Dashboard_Lab.ipynb`, then open a terminal in that folder.

### Step 2: Create a virtual environment (recommended)

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### Step 3: Install dependencies

```bash
pip install dash pandas plotly requests numpy jupyter
```

| Package | Used for |
|---|---|
| `requests` | Calling the College Scorecard API |
| `pandas`, `numpy` | Cleaning and transforming data |
| `dash` | The web dashboard (version 2.11+ for Jupyter support) |
| `plotly` | Charts and map |
| `jupyter` | Running the notebook |

`sqlite3` is part of Python's standard library, so it needs no installation.

### Step 4: Set your API key

The notebook reads the key from Colab's secrets manager, which doesn't exist on your computer. Set the key as an environment variable instead:

```bash
# macOS / Linux
export API_KEY="your-key-here"

# Windows (PowerShell)
$env:API_KEY = "your-key-here"
```

Then, in the **Setup** cell, replace the "API Secret Keys and Colab" block with:

```python
import os
API_KEY = os.environ.get("API_KEY", "DEMO_KEY")
```

The two `from google.colab import ...` lines only work inside Colab and will raise an `ImportError` locally.

### Step 5: Point the dashboard at the local database

In the **Dashboard** cell, change the database path in the settings section (1a) from the Colab path to the local file the notebook creates:

```python
DB_PATH = "colleges.db"
```

### Step 6: Start Jupyter

```bash
jupyter notebook Final_Dashboard_Lab.ipynb
```

### Step 7: Run the cells in order

| # | Cell | What it does |
|---|---|---|
| 1 | **Setup** | Imports libraries and loads the API key. Delete or comment out `!pip install -q dash` if you installed it in Step 3. |
| 2 | **API Data Ingestion** | Set `get_new_data = True` for the first run so it downloads a sample. Set it back to `False` afterwards to reuse the data without new API calls. |
| 3 | **Data Cleaning & Transformation** | Builds the cleaned DataFrames. |
| 4 | **Database Engineering** | Creates `colleges.db` and loads the three tables. |
| 5 | **Dashboard** | Starts the Dash app. |

### Step 8: Open the dashboard

The last cell prints a link, usually **http://127.0.0.1:8050/**. Open it in your browser. To show the dashboard inside the notebook instead, change the last line to:

```python
app.run(jupyter_mode="inline", debug=False)
```

To get a **new random sample of schools**, set `get_new_data = True` and re-run cells 2 to 5.

### Troubleshooting

| Problem | Fix |
|---|---|
| `NameError: name 'State' is not defined` (or `ALL`, `ctx`) | The Dash import must be `from dash import ALL, Dash, Input, Output, State, ctx, dcc, html`. |
| `ModuleNotFoundError: google.colab` | Complete Step 4. |
| `sqlite3.OperationalError: no such table` | `DB_PATH` doesn't point at the database. Complete Step 5 and make sure cell 4 ran. |
| `Address already in use` | Another app is using port 8050. Use `app.run(jupyter_mode="external", port=8051)`. |
| API returns HTTP 429 | The rate limit was reached. Wait, or use a personal key instead of `DEMO_KEY`. |
| Map shows dots but no U.S. outline | The map outline loads from Plotly's website (cdn.plot.ly), so an internet connection is needed. |

---

## Running in Google Colab

1. Upload `Final_Dashboard_Lab.ipynb` to [Google Colab](https://colab.research.google.com/).
2. Open **Secrets** (the key icon in the left sidebar), add a secret named `API_KEY` with your key as its value, and turn on notebook access.
3. Run the cells in order (set `get_new_data = True` on the first run).
4. The last cell prints a link that opens the dashboard in a new tab.

---

## Configuration

All settings are at the top of the Dashboard cell (section 1). The most useful:

| Setting | Default | Effect |
|---|---|---|
| `DB_PATH` | `"/content/colleges.db"` | Location of the SQLite database |
| `SHUFFLE_ON_LOAD` | `True` | Start every page load with a random selection |
| `DEFAULT_TUITION_ONLY` | `True` | "Only schools with tuition listed" starts on |
| `SHUFFLE_SCHOOLS` / `SHUFFLE_PROGRAMS` | `15` / `15` | How many schools and programs Shuffle selects |
| `MAX_BARS` | `30` | Most schools shown in the tuition chart |
| `ABBREVIATE_SCHOOL_NAMES` | `True` | Shorten school names ("University of" → "U.o.") |
| `COLOR_*`, `FONT_*`, sizes | — | Every color, font and size used in the dashboard |

In the ingestion cell, `ingest_random(n_pages=5, per_page=25, seed=None)` controls how many schools are sampled (about `n_pages × per_page`).

---

## Project Structure

```
.
├── Final_Dashboard_Lab.ipynb   # The whole pipeline, in five sections:
│                     #   1. Setup                          imports, API key
│                     #   2. API Data Ingestion             ingest_random() → 3 DataFrames
│                     #   3. Data Cleaning & Transformation cleaner functions → *_clean
│                     #   4. Database Engineering           schema + load → colleges.db
│                     #   5. Dashboard                      Dash layout, callbacks, run
├── colleges.db       # Created by section 4
└── README.md
```

The dashboard code is organized into numbered sections (settings, database queries, shuffle logic, formatting helpers, layout building blocks, chart helpers, page layout, callbacks, run), each with comments.

---

## Limitations

- **Sample, not census:** by default about 125 schools are sampled per run, so results describe that sample, not every U.S. college.
- **Earnings are per program, not per school:** `Earnings_Data` holds one averaged median earnings value per program across the sampled schools. The dashboard cannot show how earnings differ between schools for the same program.
- **Tuition is sticker price:** published tuition doesn't include financial aid, fees or living costs. Each school's net price calculator link (in the school list) gives a better estimate.
- **Missing data:** some schools don't report tuition, and some programs have no earnings, often because cohorts are too small to publish. These are grayed out or listed as "not shown" rather than hidden silently.
- **Mixed cohorts:** earnings use the first available follow-up period (3-year preferred), so programs may be compared across slightly different cohorts.

---

## Acknowledgments

- Data: [U.S. Department of Education, College Scorecard](https://collegescorecard.ed.gov/data/), via [api.data.gov](https://api.data.gov/).
- Built with [Pandas](https://pandas.pydata.org/), [SQLite](https://www.sqlite.org/), [Dash](https://dash.plotly.com/) and [Plotly](https://plotly.com/python/).
