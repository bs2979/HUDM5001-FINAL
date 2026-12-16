#╒══╗         ╒═════════╗ ╒═════════╗ ╒══════════╗ ╒════╗ ╒════╗ ╒══════════╗
#└┐ ╚╗        │  ╓────┐ ║ └┐  ╓───┐ ║ │ ╓─┐  ╓─┐ ║ └┐  ╓╜ └┐  ╓╜ └┐  ╓───┐  ║
# └┐ ╚╗       │  ║    └─╜  │  ║   └─╜ └─╜ │  ║ └─╜  │  ║   │  ║   │  ║   │  ║
#  └┐ ╚╗      │  ╚══════╗  │  ╚══╗        │  ║      │  ║   │  ║   │  ╚═══╛  ║
#  ╒╛ ╓╜      └──────┐  ║  │  ╓──╜        │  ║      │  ║   │  ║   │  ╓──────╜
# ╒╛ ╓╜       ╒═╗    │  ║  │  ║   ╒═╗     │  ║      │  ║   │  ║   │  ║
#╒╛ ╓╜        │ ╚════╛  ║ ╒╛  ╚═══╛ ║    ╒╛  ╚╗     │  ╚═══╛  ║  ╒╛  ╚╗
#└──╜         └─────────╜ └─────────╜    └────╜     └─────────╜  └────╜

#################################################################################################################
# Imports

import concurrent.futures         # Parallel requests
import math                       # Math stuff
import numpy as np                # Math stuff
import pandas as pd               # Dataframe and cleanup
import plotly.express as px       # Charts
import plotly.graph_objects as go # Charts
import random                     # Random numbers
import requests                   # HTTP Requests/API stuff
import re                         # RegEx for sanitization
import sqlite3                    # SQL database stuff
import subprocess                 # Subprocess stuff
import time                       # Time stuff

!pip install -q dash
from dash import ALL, Dash, Input, Output, State, ctx, dcc, html
#===================================================================================================


#################################################################################################################
# API Secret Keys and Colab

from google.colab import userdata
from google.colab import output

# College Scorecard API Key from https://api.data.gov/signup/
# Register for your API Key and save it as a secret called API_KEY
try:
    API_KEY = userdata.get("API_KEY")
except Exception:
    API_KEY = "DEMO_KEY"
#===================================================================================================


#################################################################################################################
# External IDE Support
# If an IDE doesn't support DISPLAY, default back to PRINT
try:
    from IPython.display import display
except ImportError:
    display = print
#===================================================================================================

















#╒══╗          ╒════════╗  ╒══════════╗ ╒══════╗      ╒═════════╗   ╒════════╗  ╒══════════╗  ╒════════╗
#└┐ ╚╗         │  ╓──┐  ║  └┐  ╓───┐  ║ └─┐  ╓─╜      └┐  ╓───┐ ╚╗  │  ╓──┐  ║  │ ╓─┐  ╓─┐ ║  │  ╓──┐  ║
# └┐ ╚╗        │  ║  │  ║   │  ║   │  ║   │  ║         │  ║   │  ║  │  ║  │  ║  └─╜ │  ║ └─╜  │  ║  │  ║
#  └┐ ╚╗       │  ╚══╛  ║   │  ╚═══╛  ║   │  ║         │  ║   │  ║  │  ╚══╛  ║      │  ║      │  ╚══╛  ║
#  ╒╛ ╓╜       │  ╓──┐  ║   │  ╓──────╜   │  ║         │  ║   │  ║  │  ╓──┐  ║      │  ║      │  ╓──┐  ║
# ╒╛ ╓╜        │  ║  │  ║   │  ║          │  ║         │  ║   │  ║  │  ║  │  ║      │  ║      │  ║  │  ║
#╒╛ ╓╜        ╒╛  ╚╗╒╛  ╚╗ ╒╛  ╚╗       ╒═╛  ╚═╗      ╒╛  ╚═══╛ ╓╜ ╒╛  ╚╗╒╛  ╚╗    ╒╛  ╚╗    ╒╛  ╚╗╒╛  ╚╗
#└──╜         └────╜└────╜ └────╜       └──────╜      └─────────╜  └────╜└────╜    └────╜    └────╜└────╜

#################################################################################################################
# API Ingestion Settings

BASE_URL = "https://api.data.gov/ed/collegescorecard/v1/schools.json"

SCHOOL_FIELDS = [
    "id",
    "school.name",
    "school.city",
    "school.state",
    "school.zip",
    "school.school_url",
    "school.price_calculator_url",
    "school.degrees_awarded.predominant",
    "location.lon",
    "location.lat",
    "latest.cost.tuition.in_state",
    "latest.cost.tuition.out_of_state",
    "latest.programs.cip_4_digit",          # programs + their earnings
]

# Filter just by schools with predominantly Bachelors Degrees
# 0 Not classified
# 1 Predominantly certificate-degree granting
# 2 Predominantly associate's-degree granting
# 3 Predominantly bachelor's-degree granting
# 4 Entirely graduate-degree granting

FILTERS = {
    "school.degrees_awarded.predominant": "3",
    "latest.programs.cip_4_digit.credential.level": 3,
}
#===================================================================================================

#################################################################################################################
# Functions

def _get_page(page, per_page, retries=3, fields=SCHOOL_FIELDS):
    """
    Get a page of data from the API.
    """
    params = {
        "api_key": API_KEY,
        "_fields": ",".join(fields),
        "_page": page,
        "_per_page": per_page,
        **FILTERS,
    }
    for attempt in range(retries):
        try:
            resp = requests.get(BASE_URL, params=params, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            if attempt == retries - 1:
                raise
            print(f"  page {page}: {e}, retrying...")
            time.sleep(2 * (attempt + 1))

def _median_earnings(prog):
    """First available overall median earnings, same cohort order as before."""
    earnings = prog.get("earnings") or {}
    if isinstance(earnings, dict):
        for cohort in ["3_yr", "4_yr", "1_yr", "2_yr", "5_yr", "7_yr"]:
            data = earnings.get(cohort)
            if isinstance(data, dict) and data.get("overall_median_earnings") is not None:
                return float(data["overall_median_earnings"])
    return None

def ingest_random(n_pages=5, per_page=25, seed=None):
    """
    Download a random sample of schools the data

    Parameters
    ----------
    n_pages : int
        How many random pages to download. Total schools ≈ n_pages * per_page.
    per_page : int
        Schools per page (API max is 100). The API lists schools grouped by
        state, so each page is mostly one state: more, smaller pages give a
        wider mix of states for the same number of schools.
    seed : int, optional
        Pass the same seed to get the same sample again. If None, a fresh
        seed comes from the operating system (so a random.seed() call
        elsewhere in the notebook can't make every run the same). It's
        printed so you can repeat a run you liked.

    How pages are chosen: the full list is cut into n_pages equal slices
    and one random page is taken from each slice. That spreads the sample
    over the whole list (so across many states) and is different each run.

    Returns
    -------
    df_raw, df_programs, df_earnings : DataFrames with the same columns as
    ingest_raw(), ingest_programs() and ingest_earnings().
    """
    if seed is None:
        # OS randomness: not affected by random.seed() anywhere else
        seed = random.SystemRandom().randrange(1_000_000)
    rng = random.Random(seed)
    print(f"Random seed: {seed}  (pass seed={seed} to repeat this sample)")

    # A tiny request (1 row, id only) tells us how many schools there are
    try:
        first = _get_page(0, 1, fields=["id"])
    except Exception as e:
        print(f"Failed to access the API: {e}")
        empty = pd.DataFrame()
        return empty, empty, empty

    total = first.get("metadata", {}).get("total", 0)
    total_pages = math.ceil(total / per_page)
    if total_pages == 0:
        print("No records found.")
        empty = pd.DataFrame()
        return empty, empty, empty

    # One random page from each of n_pages equal slices of the list
    n = min(n_pages, total_pages)
    bounds = [round(i * total_pages / n) for i in range(n + 1)]
    pages = [rng.randrange(bounds[i], bounds[i + 1]) for i in range(n)]
    rng.shuffle(pages)
    print(f"Found {total} schools across {total_pages} pages of {per_page}. "
          f"Fetching {len(pages)} random pages: {sorted(pages)}")

    schools, programs, earnings = [], [], []
    for k, page in enumerate(pages, 1):
        try:
            data = _get_page(page, per_page)
        except Exception as e:
            print(f"\nError fetching page {page}: {e}. Skipping it.")
            continue

        for s in data.get("results", []):
            schools.append({
                "ID": s.get("id"),
                "Institution Name": s.get("school.name"),
                "City": s.get("school.city"),
                "State": s.get("school.state"),
                "ZIP Code": s.get("school.zip"),
                "Homepage URL": s.get("school.school_url"),
                "Net Price Calculator URL": s.get("school.price_calculator_url"),
                "Predominant Degree (Raw)": s.get("school.degrees_awarded.predominant"),
                "Latitude": s.get("location.lat"),
                "Longitude": s.get("location.lon"),
                "Tuition (In-State)": s.get("latest.cost.tuition.in_state"),
                "Tuition (Out-of-State)": s.get("latest.cost.tuition.out_of_state"),
            })

            for prog in s.get("latest.programs.cip_4_digit") or []:
                title = (prog.get("title") or "").strip()
                level = (prog.get("credential") or {}).get("level")
                if not title or level != 3:
                    continue
                programs.append({
                    "ID": s.get("id"),
                    "Institution Name": s.get("school.name"),
                    "Program Name": title,
                    "Credential Level": level,
                })
                pay = _median_earnings(prog)
                if pay is not None:
                    earnings.append({
                        "Program Name": title,
                        "Credential Level": level,
                        "Median Earnings": pay,
                    })

        print(f"Progress: {k}/{len(pages)} pages, {len(schools)} schools, "
              f"{len(programs)} program rows", end="\r")
        time.sleep(0.5)  # rate limit
    print()

    # Shuffle rows so the table doesn't start with the lowest IDs (Alabama)
    df_raw = (pd.DataFrame(schools).drop_duplicates(subset="ID")
                .sample(frac=1, random_state=seed).reset_index(drop=True))
    df_programs = (pd.DataFrame(programs).drop_duplicates() if programs else
                   pd.DataFrame(columns=["ID", "Institution Name",
                                         "Program Name", "Credential Level"]))
    df_earnings = (
        pd.DataFrame(earnings)
          .groupby(["Program Name", "Credential Level"])[["Median Earnings"]]
          .mean().reset_index()
        if earnings else
        pd.DataFrame(columns=["Program Name", "Credential Level",
                              "Median Earnings"])
    )

    print(f"Finished: {len(df_raw)} schools in {df_raw['State'].nunique()} "
          f"states, {len(df_programs)} program rows, "
          f"{len(df_earnings)} programs with earnings.")
    return df_raw, df_programs, df_earnings
#===================================================================================================


#################################################################################################################
# Run

# Toggle to True on first run, then False
# This lets you re-use the data without new API requests
get_new_data = True

if get_new_data:
  df_raw, df_programs, df_earnings = ingest_random(n_pages=5, per_page=25, seed=None)


# Display raw data
display(df_raw.head())
display(df_programs.head())
display(df_earnings.head())
#===================================================================================================

















#╒══╗         ╒═════════╗   ╒════════╗  ╒══════════╗  ╒════════╗  ╒═════════╗   ╒════════╗  ╒═════════╗ ╒═════════╗
#└┐ ╚╗        └┐  ╓───┐ ╚╗  │  ╓──┐  ║  │ ╓─┐  ╓─┐ ║  │  ╓──┐  ║  └┐  ╓───┐ ╚╗  │  ╓──┐  ║  │  ╓────┐ ║ └┐  ╓───┐ ║
# └┐ ╚╗        │  ║   │  ║  │  ║  │  ║  └─╜ │  ║ └─╜  │  ║  │  ║   │  ║   │  ║  │  ║  │  ║  │  ║    └─╜  │  ║   └─╜
#  └┐ ╚╗       │  ║   │  ║  │  ╚══╛  ║      │  ║      │  ╚══╛  ║   │  ╚═══╛  ║  │  ╚══╛  ║  │  ╚══════╗  │  ╚══╗
#  ╒╛ ╓╜       │  ║   │  ║  │  ╓──┐  ║      │  ║      │  ╓──┐  ║   │  ╓───┐  ║  │  ╓──┐  ║  └──────┐  ║  │  ╓──╜
# ╒╛ ╓╜        │  ║   │  ║  │  ║  │  ║      │  ║      │  ║  │  ║   │  ║   │  ║  │  ║  │  ║  ╒═╗    │  ║  │  ║   ╒═╗
#╒╛ ╓╜        ╒╛  ╚═══╛ ╓╜ ╒╛  ╚╗╒╛  ╚╗    ╒╛  ╚╗    ╒╛  ╚╗╒╛  ╚╗ ╒╛  ╚═══╛ ╓╜ ╒╛  ╚╗╒╛  ╚╗ │ ╚════╛  ║ ╒╛  ╚═══╛ ║
#└──╜         └─────────╜  └────╜└────╜    └────╜    └────╜└────╜ └─────────╜  └────╜└────╜ └─────────╜ └─────────╜

#################################################################################################################
# Database setup

# Connect to database
conn = sqlite3.connect('colleges.db')
cursor = conn.cursor()

# Drop existing tables if they exist
cursor.execute("DROP TABLE IF EXISTS School_Data")
cursor.execute("DROP TABLE IF EXISTS Program_Data")
cursor.execute("DROP TABLE IF EXISTS Earnings_Data")

# Create School_Data with Institution ID as the primary key
cursor.execute('''
CREATE TABLE School_Data (
    id INTEGER PRIMARY KEY,
    institution_name TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT,
    homepage_url TEXT,
    net_price_calculator_url TEXT,
    predominant_degree TEXT,
    longitude REAL,
    latitude REAL,
    location TEXT,
    tuition_in_state REAL,
    tuition_out_of_state REAL
)
''')

# Create Program_Data table
cursor.execute('''
CREATE TABLE Program_Data (
    id INTEGER,
    institution_name TEXT,
    program_name TEXT,
    credential_level TEXT,
    FOREIGN KEY(id) REFERENCES School_Data(id)
)
''')

# Create Earnings_Data table (Program Name as Key)
cursor.execute('''
CREATE TABLE Earnings_Data (
    program_name TEXT PRIMARY KEY,
    credential_level TEXT,
    median_earnings REAL
)
''')

conn.commit()
print("Database tables created successfully!")
#===================================================================================================


#################################################################################################################
# Load Database

# Populate School_Data from df_raw_clean
if 'df_raw_clean' in globals() and not df_raw_clean.empty:
    df_school_load = df_raw_clean.rename(columns={
        'ID': 'id',
        'Institution Name': 'institution_name',
        'City': 'city',
        'State': 'state',
        'ZIP Code': 'zip_code',
        'Homepage': 'homepage_url',
        'Net Price Calculator': 'net_price_calculator_url',
        'Predominant Degree': 'predominant_degree',
        'Longitude': 'longitude',
        'Latitude': 'latitude',
        'Location': 'location',
        'Tuition (In-State)': 'tuition_in_state',
        'Tuition (Out-of-State)': 'tuition_out_of_state'
    })
    # Drop duplicates to ensure PRIMARY KEY constraint is respected
    df_school_load = df_school_load.drop_duplicates(subset=['id'])
    df_school_load.to_sql('School_Data', conn, if_exists='append', index=False)
    print("School_Data loaded successfully!")

# Populate Program_Data from df_programs_clean
if 'df_programs_clean' in globals() and not df_programs_clean.empty:
    df_program_load = df_programs_clean.rename(columns={
        'ID': 'id',
        'Institution Name': 'institution_name',
        'Program Name': 'program_name',
        'Credential Level': 'credential_level'
    })
    df_program_load.to_sql('Program_Data', conn, if_exists='append', index=False)
    print("Program_Data loaded successfully!")

# Populate Earnings_Data from df_earnings_clean
if 'df_earnings_clean' in globals() and not df_earnings_clean.empty:
    df_earnings_load = df_earnings_clean.rename(columns={
        'Program Name': 'program_name',
        'Credential Level': 'credential_level',
        'Median Earnings': 'median_earnings'
    })
    # Ensure program name is unique to respect primary key on Earnings_Data
    df_earnings_load = df_earnings_load.drop_duplicates(subset=['program_name'])
    df_earnings_load.to_sql('Earnings_Data', conn, if_exists='append', index=False)
    print("Earnings_Data loaded successfully!")

conn.commit()
conn.close()

print("Database load complete!")
#===================================================================================================























#╒══╗         ╒═════════╗   ╒════════╗  ╒═════════╗ ╒════╗╒════╗ ╒═════════╗  ╒═════════╗  ╒════════╗  ╒══════════╗ ╒═════════╗
#└┐ ╚╗        └┐  ╓───┐ ╚╗  │  ╓──┐  ║  │  ╓────┐ ║ └┐  ╓╜└┐  ╓╜ └┐  ╓───┐ ╚╗ │  ╓───┐  ║  │  ╓──┐  ║  └┐  ╓───┐  ║ └┐  ╓───┐ ╚╗
# └┐ ╚╗        │  ║   │  ║  │  ║  │  ║  │  ║    └─╜  │  ║  │  ║   │  ║   │  ║ │  ║   │  ║  │  ║  │  ║   │  ║   │  ║  │  ║   │  ║
#  └┐ ╚╗       │  ║   │  ║  │  ╚══╛  ║  │  ╚══════╗  │  ╚══╛  ║   │  ╚═══╛  ║ │  ║   │  ║  │  ╚══╛  ║   │  ╚═══╛  ║  │  ║   │  ║
#  ╒╛ ╓╜       │  ║   │  ║  │  ╓──┐  ║  └──────┐  ║  │  ╓──┐  ║   │  ╓───┐  ║ │  ║   │  ║  │  ╓──┐  ║   │  ╓┐  ╓──╜  │  ║   │  ║
# ╒╛ ╓╜        │  ║   │  ║  │  ║  │  ║  ╒═╗    │  ║  │  ║  │  ║   │  ║   │  ║ │  ║   │  ║  │  ║  │  ║   │  ║└┐ ╚╗    │  ║   │  ║
#╒╛ ╓╜        ╒╛  ╚═══╛ ╓╜ ╒╛  ╚╗╒╛  ╚╗ │ ╚════╛  ║ ╒╛  ╚╗╒╛  ╚╗ ╒╛  ╚═══╛ ╓╜ │  ╚═══╛  ║ ╒╛  ╚╗╒╛  ╚╗ ╒╛  ╚╗└┐ ╚═╗ ╒╛  ╚═══╛ ╓╜
#└──╜         └─────────╜  └────╜└────╜ └─────────╜ └────╜└────╜ └─────────╜  └─────────╜ └────╜└────╜ └────╜ └───╜ └─────────╜

"""
=============================================================================
 Undergrad Info dashboard  (Dash + Plotly)
=============================================================================

Built on three SQLite tables:
    School_Data    one row per school (location, links, tuition)
    Program_Data   which programs each school offers
    Earnings_Data  median earnings per program

How the dashboard flows
    1. States checklist (+ "only schools with tuition" filter)
           -> School list, one checkbox per school
    2. Checked schools
           -> Programs dropdown options, tuition bar chart, map
    3. Selected programs
           -> Salary vs. tuition bubble chart
    Shuffle button: checks 15 random schools (different states, mixed
    tuition types) and 15 programs spread out by earnings.

File layout
    1. Settings
         2a. Data & behavior
         2b. Colors
         2c. Fonts
         2d. Sizes
         2e. Text labels
         2f. Style dictionaries (built from 2b-2d)
         2g. Page CSS (built from 2b-2d)
    2. Database queries
    3. Shuffle logic
    4. Small formatting helpers
    5. Layout building blocks (panels, school rows, ...)
    6. Chart helpers
    7. App and page layout
    8. Callbacks
    9. Run
"""

"""
=============================================================================
 Undergrad Info dashboard  (Dash + Plotly)
=============================================================================

Built on three SQLite tables:
    School_Data    one row per school (location, links, tuition)
    Program_Data   which programs each school offers
    Earnings_Data  median earnings per program

How the dashboard flows
    1. States checklist (+ "only schools with tuition" filter)
           -> School list, one checkbox per school
    2. Checked schools
           -> Programs dropdown options, tuition bar chart, map
    3. Selected programs
           -> Salary vs. tuition bubble chart
    Shuffle button: checks 15 random schools (different states, mixed
    tuition types) and 15 programs spread out by earnings.

File layout
    1. Imports
    2. Settings            <- every color, size, style and label lives here
         2a. Data & behavior
         2b. Colors
         2c. Fonts
         2d. Sizes
         2e. Text labels
         2f. Style dictionaries (built from 2b-2d)
         2g. Page CSS (built from 2b-2d)
    3. Database queries
    4. Shuffle logic
    5. Small formatting helpers
    6. Layout building blocks (panels, school rows, ...)
    7. Chart helpers
    8. App and page layout
    9. Callbacks
   10. Run

Colab: run `!pip install -q dash` in one cell, upload colleges.db to
       /content, then paste this whole script into the next cell and run it.
"""



# ===========================================================================
# 1. SETTINGS
#    Change the look and behavior of the dashboard here. Nothing below this
#    section hard-codes a color, size or style.
# ===========================================================================

# ---------------------------------------------------------------------------
# 1a. Data & behavior
# ---------------------------------------------------------------------------
DB_PATH = "/content/colleges.db"     # path to the SQLite file

MAX_BARS = 30                # most schools shown in the tuition bar chart
SHUFFLE_SCHOOLS = 15         # schools the Shuffle button checks
SHUFFLE_PROGRAMS = 15        # programs the Shuffle button selects
SHUFFLE_EARNINGS_WEIGHT = 1.4  # >1 = Shuffle spreads programs more by pay
SHUFFLE_RANDOM_CHOICES = 3   # Shuffle picks randomly among this many
                             # "farthest" programs, so runs differ
DEFAULT_STATES_CHECKED = 1   # how many states are checked on first load
                             # (only used when SHUFFLE_ON_LOAD is False)
SHUFFLE_ON_LOAD = True       # start every page load with a fresh Shuffle
DEFAULT_TUITION_ONLY = True  # "Only schools with tuition listed" starts on

BAR_LABEL_CHARS = 24         # school names longer than this get "…" on axis
BUBBLE_LABEL_CHARS = 22      # program names longer than this get "…"

# School names: shorten common words in the list and chart labels.
# Hovering a name (or a bar) still shows the full name.
ABBREVIATE_SCHOOL_NAMES = True

# (full text, abbreviation), applied in this order, whole words only and
# case-sensitive. Longer phrases must come before the words inside them
# ("University of" before "University").
SCHOOL_NAME_ABBREVIATIONS = [
    ("The ", ""),                           # only at the start of a name
    ("-Main Campus", ""),                   # common Scorecard suffix
    ("Agricultural and Mechanical", "A&M"),
    ("Community College", "CC"),
    ("Junior College", "JC"),
    ("University of", "U.o."),
    ("University", "U."),
    ("College of", "Co.o."),
    ("College", "Co."),
    ("Institute of Technology", "Inst. of Tech."),
    ("Institute", "Inst."),
    ("Polytechnic", "Poly."),
    ("Technology", "Tech."),
    ("Technical", "Tech."),
    ("International", "Intl."),
    ("Theological", "Theol."),
    ("School of","Sch.o."),
    ("School", "Sch."),
    ("Academy of", "Acad.o."),
    ("Seminary", "Sem."),
    ("Academy", "Acad."),
    ("Sciences", "Sci."),
    ("Science", "Sci."),
    ("Medical", "Med."),
    ("Center", "Ctr."),
    ("Saint", "St."),
    ("Mount", "Mt."),
    ("Fort", "Ft."),
    ("and", "&"),
]

# Columns read from School_Data
SCHOOL_COLUMNS = [
    "id", "institution_name", "city", "state", "zip_code", "homepage_url",
    "net_price_calculator_url", "predominant_degree", "longitude", "latitude",
    "tuition_in_state", "tuition_out_of_state",
]

# ---------------------------------------------------------------------------
# 1b. Colors
# ---------------------------------------------------------------------------
# Palette built around the tuition colors:
#   blues  (#6dabec, #3c91ec)  in-state / out-of-state tuition
#   teal   (#2bb39a)           same tuition for everyone, "good value"
#   navy                       page accent (header, buttons, checkboxes),
#                              darker than the data blues so UI and data
#                              don't blend together
#   warm sand / coral / brick  the complementary contrast, used only for
#                              "expensive" / "low value" in color scales

# Accent
COLOR_PRIMARY = "#1f5fa6"            # buttons, checkboxes, dividers, links
COLOR_PRIMARY_DARK = "#17406f"       # header gradient start, button hover
COLOR_LINK = "#1f5fa6"               # "Website" / "Net price calculator"
COLOR_WHITE = "#ffffff"

# Text (cool slate grays that match the navy)
COLOR_TEXT = "#24364f"               # chart text, button text
COLOR_TEXT_STRONG = "#1b2638"        # tuition amounts in the school list
COLOR_TEXT_TITLE = "#17406f"         # panel titles
COLOR_TEXT_MUTED = "#5f6b7a"         # addresses, "Sort:" labels, counts
COLOR_TEXT_DETAIL = "#4f5b6a"        # degree / links line under a school
COLOR_TEXT_FAINT = "#8592a3"         # captions, notes, empty-chart messages
COLOR_TEXT_MISSING = "#b3bcc8"       # "—" and "no earnings data"
COLOR_HEADER_SUBTITLE = "#cfe3f9"    # subtitle text on the navy header

# Page surfaces (light blue-gray tints)
COLOR_PAGE_BG = "#f1f5fa"
COLOR_PANEL_BG = "#ffffff"
COLOR_PANEL_BORDER = "#d3dde9"
COLOR_BOX_BORDER = "#e2e9f2"         # borders of the scrolling lists
COLOR_BUTTON_BORDER = "#c5d4e6"
COLOR_SCROLLBAR = "#c5d4e6"
PANEL_SHADOW = "0 2px 6px rgba(23,64,111,0.07)"

# School list rows (tints of the in-state blue)
COLOR_ROW_BORDER = "#edf1f6"
COLOR_ROW_STRIPE = "#f6f9fd"         # every other row
COLOR_ROW_HOVER = "#e9f2fd"
COLOR_ROW_CHECKED = "#dbeafc"
COLOR_DIVIDER_BG = "#ecf3fc"         # letter / state divider bar
COLOR_DIVIDER_LINE = "#cde0f7"

# Data colors (used in charts and the dropdown)
COLOR_IN_STATE = "#6dabec"           # light blue: in-state tuition
COLOR_OUT_STATE = "#3c91ec"          # blue: out-of-state tuition
COLOR_SAME_TUITION = "#2bb39a"       # teal: same price for everyone
COLOR_EARNINGS = "#1f8a74"           # dark teal: earnings in the dropdown
COLOR_NO_DATA = "#c2cbd6"            # map dots with no tuition listed

# Warm complements (only for "expensive" / "low value")
COLOR_SAND = "#f4cf7a"
COLOR_CORAL = "#f08a5d"
COLOR_BRICK = "#cf4f5c"

# Chart details
COLOR_GRID = "#edf1f6"
COLOR_GRID_LIGHT = "#f2f5f9"         # vertical grid in the bubble chart
COLOR_QUADRANT_LINE = "#b4c3d6"
COLOR_QUADRANT_GOOD = "#1f8a74"      # "High pay · lower cost" (dark teal)
COLOR_QUADRANT_NEUTRAL = "#5d7594"
COLOR_QUADRANT_BAD = "#c4573a"       # "Lower pay · higher cost" (dark coral)
COLOR_ANNOTATION_BG = "rgba(255,255,255,0.75)"
COLOR_LEGEND_BG = "rgba(255,255,255,0.7)"
COLOR_TRANSPARENT = "rgba(0,0,0,0)"

# Map
COLOR_MAP_LAND = "#eef3f8"
COLOR_MAP_BORDERS = "#c5d4e6"
COLOR_MAP_LAKES = "#d6e8fb"

# Color scales (position 0-1 -> color)
COST_SCALE = [            # map dots: cheap (teal) -> expensive (brick)
    [0.0, COLOR_SAME_TUITION], [0.4, COLOR_SAND],
    [0.7, COLOR_CORAL], [1.0, COLOR_BRICK],
]
VALUE_SCALE = [           # bubbles: salary ÷ tuition, low (coral) -> high
    [0.0, COLOR_CORAL], [0.5, COLOR_SAND],
    [0.75, COLOR_SAME_TUITION], [1.0, COLOR_OUT_STATE],
]

# ---------------------------------------------------------------------------
# 1c. Fonts
# ---------------------------------------------------------------------------
FONT_FAMILY = "system-ui, -apple-system, Segoe UI, Roboto, sans-serif"

FONT_SIZE_HEADER = "28px"
FONT_SIZE_SUBTITLE = "14px"
FONT_SIZE_PANEL_TITLE = "15px"
FONT_SIZE_BODY = "13px"
FONT_SIZE_SMALL = "12px"

CHART_FONT_SIZE = 12              # axis and legend text
CHART_EMPTY_FONT_SIZE = 14        # "Check schools to ..." messages
BUBBLE_LABEL_FONT_SIZE = 11       # program names next to bubbles
QUADRANT_FONT_SIZE = 12           # corner labels in the bubble chart

# ---------------------------------------------------------------------------
# 1d. Sizes
# ---------------------------------------------------------------------------
# Page and panels
PAGE_PADDING = "18px"
GAP = "14px"                      # space between panels
PANEL_PADDING = "14px"
PANEL_RADIUS = "8px"
BOX_RADIUS = "6px"                # scrolling lists, buttons
ROW1_COLUMNS = "2fr 3fr"          # Filters | Schools
ROW2_COLUMNS = "3fr 2fr"          # Tuition chart | Map

# Lists and dropdown
STATE_LIST_HEIGHT = "220px"
SCHOOL_LIST_HEIGHT = "460px"
STATE_LABEL_WIDTH = "60px"        # width of each state in the checklist
DROPDOWN_MENU_HEIGHT = 420        # px, open Programs menu
DROPDOWN_OPTION_HEIGHT = 32       # px, each program row in the menu
PROGRAM_NAME_WIDTH = "250px"      # name column in the Programs menu
CHECKBOX_SIZE = "16px"            # school checkboxes

# Tuition columns in the school list
TUITION_IN_WIDTH = "130px"
TUITION_OUT_WIDTH = "160px"
TUITION_SAME_WIDTH = "290px"      # = the two above, so columns line up

# Charts
TUITION_CHART_HEIGHT = 380
MAP_HEIGHT = 380
BUBBLE_CHART_HEIGHT = 520
BAR_GAP = 0.25
BAR_CORNER_RADIUS = 4
MAP_DOT_SIZE = 12
MAP_NO_DATA_DOT_SIZE = 9
MAP_DOT_OPACITY = 0.92
MAP_NO_DATA_DOT_OPACITY = 0.9
MAP_DOT_OUTLINE_WIDTH = 1.2
MAP_COLORBAR_THICKNESS = 10
BUBBLE_MAX_PX = 58                # diameter of the largest bubble
BUBBLE_MIN_PX = 9                 # smallest bubble still visible
BUBBLE_OPACITY = 0.88
BUBBLE_OUTLINE_WIDTH = 2
BUBBLE_COLORBAR_THICKNESS = 12

# ---------------------------------------------------------------------------
# 1e. Text labels
# ---------------------------------------------------------------------------
APP_TITLE = "Undergrad Program Explorer"
HEADER_ALIGN = "left"             # header title: "left", "center" or "right"
APP_SUBTITLE = "Compare schools, tuition and salary expectations by program"

# "Tuition used" choice -> labels on the map and the bubble chart
MAP_BASIS_LABEL = {"any": "Tuition", "in": "In-state tuition",
                   "out": "Out-of-state tuition"}
BUBBLE_BASIS_LABEL = {"any": "Avg. tuition", "in": "Avg. in-state tuition",
                      "out": "Avg. out-of-state tuition"}

# Corner labels of the bubble chart: (x, y, x-anchor, y-anchor, text, color)
QUADRANT_LABELS = [
    (0.01, 0.99, "left", "top", "High pay · lower cost", COLOR_QUADRANT_GOOD),
    (0.99, 0.99, "right", "top", "High pay · higher cost",
     COLOR_QUADRANT_NEUTRAL),
    (0.01, 0.01, "left", "bottom", "Lower pay · lower cost",
     COLOR_QUADRANT_NEUTRAL),
    (0.99, 0.01, "right", "bottom", "Lower pay · higher cost",
     COLOR_QUADRANT_BAD),
]

# ---------------------------------------------------------------------------
# 1f. Style dictionaries (built from the colors, fonts and sizes above)
# ---------------------------------------------------------------------------
PAGE_STYLE = {
    "fontFamily": FONT_FAMILY,
    "backgroundColor": COLOR_PAGE_BG,
    "padding": PAGE_PADDING,
    "minHeight": "100vh",
}
PANEL_STYLE = {
    "backgroundColor": COLOR_PANEL_BG,
    "border": f"1px solid {COLOR_PANEL_BORDER}",
    "borderRadius": PANEL_RADIUS,
    "padding": PANEL_PADDING,
    "boxShadow": PANEL_SHADOW,
    "minWidth": 0,
}
PANEL_TITLE_STYLE = {
    "margin": "0 0 10px 0",
    "fontSize": FONT_SIZE_PANEL_TITLE,
    "color": COLOR_TEXT_TITLE,
    "textTransform": "uppercase",
    "letterSpacing": "0.6px",
}
GRID_ROW_STYLE = {"display": "grid", "gap": GAP, "marginBottom": GAP}

# Header banner
HEADER_STYLE = {
    **PANEL_STYLE,
    "textAlign": HEADER_ALIGN,
    "marginBottom": GAP,
    "background": f"linear-gradient(90deg, {COLOR_PRIMARY_DARK}, "
                  f"{COLOR_PRIMARY})",
    "border": "none",
    "padding": PAGE_PADDING,
}
HEADER_TITLE_STYLE = {"margin": 0, "fontSize": FONT_SIZE_HEADER,
                      "color": COLOR_WHITE, "letterSpacing": "0.5px"}
HEADER_SUBTITLE_STYLE = {"color": COLOR_HEADER_SUBTITLE,
                         "fontSize": FONT_SIZE_SUBTITLE, "marginTop": "4px"}

# Labels, captions and toolbars
FIELD_LABEL_STYLE = {"fontWeight": 600}
SORT_LABEL_STYLE = {"marginRight": "6px", "color": COLOR_TEXT_MUTED}
CAPTION_STYLE = {"fontSize": FONT_SIZE_SMALL, "color": COLOR_TEXT_FAINT}
EMPTY_MESSAGE_STYLE = {"color": COLOR_TEXT_FAINT}
COUNT_STYLE = {"color": COLOR_TEXT_MUTED, "marginRight": "10px",
               "whiteSpace": "nowrap"}
BUTTON_ROW_STYLE = {"margin": "6px 0"}
INLINE_GROUP_STYLE = {"display": "flex", "alignItems": "center",
                      "fontSize": FONT_SIZE_BODY}
LABEL_AND_SORT_STYLE = {"display": "flex", "alignItems": "center",
                        "justifyContent": "space-between", "flexWrap": "wrap"}
SCHOOL_TOOLBAR_STYLE = {"display": "flex", "alignItems": "center",
                        "flexWrap": "wrap", "rowGap": "6px",
                        "marginBottom": "8px"}
SCHOOL_SORT_STYLE = {"display": "flex", "alignItems": "center",
                     "marginLeft": "auto", "whiteSpace": "nowrap"}
BASIS_TOOLBAR_STYLE = {"display": "flex", "alignItems": "center",
                       "flexWrap": "wrap", "fontSize": FONT_SIZE_BODY,
                       "marginBottom": "4px"}

# Radio buttons and checklists
RADIO_INPUT_STYLE = {"marginRight": "4px"}
RADIO_LABEL_STYLE = {"marginRight": "10px"}
RADIO_LABEL_WIDE_STYLE = {"marginRight": "14px"}
STATE_LIST_STYLE = {
    "maxHeight": STATE_LIST_HEIGHT,
    "overflowY": "auto",
    "border": f"1px solid {COLOR_BOX_BORDER}",
    "borderRadius": BOX_RADIUS,
    "padding": "8px",
    "marginBottom": GAP,
}
STATE_LABEL_STYLE = {"width": STATE_LABEL_WIDTH, "marginBottom": "4px"}
TUITION_FILTER_STYLE = {"marginBottom": GAP}
DROPDOWN_STYLE = {"marginTop": "6px"}

# School list
SCHOOL_LIST_STYLE = {
    "maxHeight": SCHOOL_LIST_HEIGHT,
    "overflowY": "auto",
    "border": f"1px solid {COLOR_BOX_BORDER}",
    "borderRadius": BOX_RADIUS,
}
SCHOOL_ROW_STYLE = {
    "display": "flex",
    "alignItems": "center",
    "gap": "10px",
    "padding": "7px 10px",
    "borderBottom": f"1px solid {COLOR_ROW_BORDER}",
}
SCHOOL_CHECKBOX_STYLE = {"width": CHECKBOX_SIZE, "height": CHECKBOX_SIZE,
                         "cursor": "pointer"}
SCHOOL_INFO_STYLE = {"flex": 1, "minWidth": 0}
SCHOOL_ADDRESS_STYLE = {"color": COLOR_TEXT_MUTED}
SCHOOL_DETAILS_STYLE = {"fontSize": FONT_SIZE_SMALL, "color": COLOR_TEXT_DETAIL}
SCHOOL_TUITION_STYLE = {"whiteSpace": "nowrap", "fontSize": FONT_SIZE_BODY}
DIVIDER_STYLE = {
    "position": "sticky",              # stays at the top while scrolling
    "top": 0,
    "zIndex": 1,
    "backgroundColor": COLOR_DIVIDER_BG,
    "color": COLOR_PRIMARY,
    "fontWeight": 700,
    "fontSize": FONT_SIZE_BODY,
    "padding": "3px 8px",
    "borderTop": f"2px solid {COLOR_PRIMARY}",
    "borderBottom": f"1px solid {COLOR_DIVIDER_LINE}",
}

# Programs dropdown options
PROGRAM_OPTION_STYLE = {"display": "inline-block", "whiteSpace": "nowrap"}
PROGRAM_NAME_STYLE = {
    "display": "inline-block",
    "width": PROGRAM_NAME_WIDTH,
    "overflow": "hidden",
    "textOverflow": "ellipsis",
    "whiteSpace": "nowrap",
    "verticalAlign": "bottom",
}
PROGRAM_EARNINGS_STYLE = {"color": COLOR_EARNINGS, "fontWeight": 600,
                          "fontSize": FONT_SIZE_BODY, "marginLeft": "8px",
                          "whiteSpace": "nowrap"}
PROGRAM_NO_EARNINGS_STYLE = {**PROGRAM_EARNINGS_STYLE,
                             "color": COLOR_TEXT_MISSING, "fontWeight": 400,
                             "fontSize": FONT_SIZE_SMALL}

# Chart config shared by every dcc.Graph
GRAPH_CONFIG = {"displayModeBar": False}
LOADING_TYPE = "circle"

# ---------------------------------------------------------------------------
# 1g. Page CSS (hover, stripes, checked rows, buttons, scrollbars)
#     Dash inline styles can't do :hover or :has(), so these live in CSS.
#     Built from the variables above, so colors stay in one place.
# ---------------------------------------------------------------------------
PAGE_CSS = f"""
  body {{ margin: 0; }}
  input[type=checkbox], input[type=radio] {{ accent-color: {COLOR_PRIMARY}; }}

  /* School list rows */
  .school-row {{ transition: background-color .12s; }}
  .school-row.stripe {{ background-color: {COLOR_ROW_STRIPE}; }}
  .school-row:hover {{ background-color: {COLOR_ROW_HOVER}; }}
  .school-row:has(input:checked) {{
      background-color: {COLOR_ROW_CHECKED};
      box-shadow: inset 4px 0 0 {COLOR_PRIMARY};
  }}

  /* Buttons */
  .btn {{
      font-size: {FONT_SIZE_SMALL}; padding: 4px 10px; margin-right: 6px;
      border: 1px solid {COLOR_BUTTON_BORDER}; border-radius: {BOX_RADIUS};
      background: {COLOR_WHITE}; color: {COLOR_TEXT}; cursor: pointer;
  }}
  .btn:hover {{
      background: {COLOR_ROW_HOVER}; border-color: {COLOR_PRIMARY};
      color: {COLOR_PRIMARY};
  }}
  .btn.primary {{
      background: {COLOR_PRIMARY}; border-color: {COLOR_PRIMARY};
      color: {COLOR_WHITE};
  }}
  .btn.primary:hover {{
      background: {COLOR_PRIMARY_DARK}; border-color: {COLOR_PRIMARY_DARK};
      color: {COLOR_WHITE};
  }}

  /* Scrollbars of the lists */
  .scroll-box::-webkit-scrollbar {{ width: 8px; }}
  .scroll-box::-webkit-scrollbar-thumb {{
      background: {COLOR_SCROLLBAR}; border-radius: 4px;
  }}
  .scroll-box::-webkit-scrollbar-track {{ background: transparent; }}

  #state-checklist label:hover {{ color: {COLOR_PRIMARY}; }}

  /* Links in the school list */
  .school-row a {{ color: {COLOR_LINK}; text-decoration: none; }}
  .school-row a:hover {{ text-decoration: underline; }}
"""


# ===========================================================================
# 2. DATABASE QUERIES
# ===========================================================================
def query(sql, params=()):
    """Run a SQL query and return the result as a DataFrame."""
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def placeholders(values):
    """'?,?,?' for a SQL IN (...) list with one ? per value."""
    return ",".join("?" for _ in values)


# Every state in the database, for the States checklist
ALL_STATES = query(
    "SELECT DISTINCT state FROM School_Data WHERE state IS NOT NULL ORDER BY state"
)["state"].tolist()


def schools_in_states(states, tuition_only=False):
    """All schools in the given states. With tuition_only, only schools that
    list at least one tuition amount."""
    if not states:
        return pd.DataFrame(columns=SCHOOL_COLUMNS)
    tuition_filter = (
        " AND (tuition_in_state IS NOT NULL OR tuition_out_of_state IS NOT NULL)"
        if tuition_only else ""
    )
    return query(
        f"SELECT {', '.join(SCHOOL_COLUMNS)} FROM School_Data "
        f"WHERE state IN ({placeholders(states)}){tuition_filter} "
        f"ORDER BY institution_name",
        list(states),
    )


def schools_by_id(ids):
    """The schools with the given ids."""
    if not ids:
        return pd.DataFrame(columns=SCHOOL_COLUMNS)
    return query(
        f"SELECT {', '.join(SCHOOL_COLUMNS)} FROM School_Data "
        f"WHERE id IN ({placeholders(ids)}) ORDER BY institution_name",
        list(ids),
    )


def programs_for_schools(ids):
    """Names of all programs offered by at least one of the given schools."""
    if not ids:
        return []
    return query(
        f"SELECT DISTINCT program_name FROM Program_Data "
        f"WHERE id IN ({placeholders(ids)}) AND program_name IS NOT NULL "
        f"ORDER BY program_name",
        list(ids),
    )["program_name"].tolist()


def program_value(school_ids, programs):
    """One row per selected program: median earnings, how many checked
    schools offer it, and the average tuition at those schools (in-state,
    out-of-state, and "either" = in-state if listed, else out-of-state)."""
    if not programs or not school_ids:
        return pd.DataFrame()
    return query(
        f"""
        WITH offered AS (            -- one row per (school, program)
            SELECT DISTINCT id, program_name FROM Program_Data
            WHERE id IN ({placeholders(school_ids)})
              AND program_name IN ({placeholders(programs)})
        )
        SELECT e.program_name, e.credential_level, e.median_earnings,
               COUNT(DISTINCT o.id) AS school_count,
               AVG(s.tuition_in_state) AS tuition_in,
               AVG(s.tuition_out_of_state) AS tuition_out,
               AVG(COALESCE(s.tuition_in_state, s.tuition_out_of_state))
                   AS tuition_any
        FROM offered o
        JOIN Earnings_Data e ON e.program_name = o.program_name
        JOIN School_Data s   ON s.id = o.id
        GROUP BY e.program_name, e.credential_level, e.median_earnings
        """,
        list(school_ids) + list(programs),
    )


# ===========================================================================
# 3. SHUFFLE LOGIC
# ===========================================================================
def tuition_type(in_state, out_state):
    """Classify a school's tuition: 'both', 'same', 'in only', 'out only'
    or 'none'."""
    has_in, has_out = pd.notna(in_state), pd.notna(out_state)
    if has_in and has_out:
        return "same" if in_state == out_state else "both"
    if has_in:
        return "in only"
    if has_out:
        return "out only"
    return "none"


def shuffle_schools(n, tuition_only=False):
    """Randomly pick n schools: one per state where possible, rotating
    through tuition types (both / same / in-state only / out-of-state only)
    so the picks are a mix. Schools with no tuition are only used if there
    aren't enough others (and never when tuition_only is on)."""
    df = query("SELECT id, state, tuition_in_state, tuition_out_of_state "
               "FROM School_Data")
    df["type"] = [tuition_type(a, b) for a, b in
                  zip(df["tuition_in_state"], df["tuition_out_of_state"])]
    if tuition_only:
        df = df[df["type"] != "none"]

    # One shuffled pool of (id, state) per tuition type
    pools = {}
    for t, group in df.groupby("type"):
        ids = group[["id", "state"]].values.tolist()
        random.shuffle(ids)
        pools[t] = ids

    picked, used_states = [], set()
    types = [t for t in pools if t != "none"]
    random.shuffle(types)

    def take(t, new_state_only):
        """Move one school of type t into picked; False if none left."""
        for k, (sid, st) in enumerate(pools[t]):
            if not new_state_only or st not in used_states:
                pools[t].pop(k)
                picked.append(int(sid))
                used_states.add(st)
                return True
        return False

    # Pass 1: rotate through tuition types, each pick from a new state.
    # Pass 2: same rotation, states may repeat (not enough states).
    # Pass 3: fall back to schools with no tuition listed.
    for new_state_only, allowed in ((True, types), (False, types),
                                    (False, ["none"])):
        active = [t for t in allowed if t in pools]
        while len(picked) < n and active:
            for t in list(active):
                if len(picked) >= n:
                    break
                if not take(t, new_state_only):
                    active.remove(t)
    return picked


def shuffle_programs(school_ids, n):
    """Pick n programs offered by the given schools, spread out by earnings
    (and by tuition) so the salary vs. tuition chart is spread out.

    Works like "farthest point" sampling on the chart: start from a random
    program, then keep adding the program farthest from everything already
    picked (choosing randomly among the few farthest so every shuffle
    differs). Earnings count more than tuition (SHUFFLE_EARNINGS_WEIGHT).
    Programs without earnings or tuition data are only used to fill up if
    there aren't enough others."""
    offered = programs_for_schools(school_ids)
    if not offered:
        return []

    df = program_value(school_ids, offered)
    df = (df.dropna(subset=["median_earnings", "tuition_any"])
            .drop_duplicates("program_name")
            .reset_index(drop=True)) if not df.empty else df

    picked = []
    if not df.empty:
        def scaled(col, weight):
            """Column rescaled to 0..weight."""
            v = df[col].astype(float)
            span = (v.max() - v.min()) or 1.0
            return ((v - v.min()) / span * weight).tolist()

        xs = scaled("tuition_any", 1.0)
        ys = scaled("median_earnings", SHUFFLE_EARNINGS_WEIGHT)
        remaining = list(range(len(df)))
        first = random.choice(remaining)
        chosen = [first]
        remaining.remove(first)

        # Squared distance from each remaining program to the nearest pick
        nearest = {i: (xs[i] - xs[first]) ** 2 + (ys[i] - ys[first]) ** 2
                   for i in remaining}
        while remaining and len(chosen) < n:
            far = sorted(remaining, key=lambda i: nearest[i], reverse=True)
            pick = random.choice(far[:SHUFFLE_RANDOM_CHOICES])
            chosen.append(pick)
            remaining.remove(pick)
            del nearest[pick]
            for i in remaining:
                d = (xs[i] - xs[pick]) ** 2 + (ys[i] - ys[pick]) ** 2
                if d < nearest[i]:
                    nearest[i] = d
        picked = df.loc[chosen, "program_name"].tolist()

    if len(picked) < n:   # top up with programs that lack data
        rest = [p for p in offered if p not in picked]
        random.shuffle(rest)
        picked += rest[:n - len(picked)]
    return sorted(picked)


def shuffle_selection(tuition_only, program_sort="name"):
    """Everything the Shuffle button sets, in one place, so the button and
    the page load (SHUFFLE_ON_LOAD) do exactly the same thing.
    Returns (states to check, selection store, program options,
    selected programs)."""
    school_ids = shuffle_schools(SHUFFLE_SCHOOLS, tuition_only)
    states = sorted(set(schools_by_id(school_ids)["state"].dropna()))
    selection = {str(i): True for i in school_ids}
    options = program_options(school_ids, program_sort)
    chosen = shuffle_programs(school_ids, SHUFFLE_PROGRAMS)
    return states, selection, options, chosen


# ===========================================================================
# 4. SMALL FORMATTING HELPERS
# ===========================================================================
def money(v):
    """12345 -> '$12,345'; missing -> '—'."""
    return "—" if pd.isna(v) else f"${v:,.0f}"


def full_url(u):
    """Add https:// to links stored without it."""
    u = str(u)
    return u if u.startswith("http") else f"https://{u}"


def abbreviate_name(name):
    """Shorten a school name using SCHOOL_NAME_ABBREVIATIONS, e.g.
        "The University of Texas at Austin"      -> "U.o. Texas at Austin"
        "Massachusetts Institute of Technology"  -> "Massachusetts Inst. of Tech."
        "College of Saint Benedict"              -> "Co.o. St. Benedict"
    Returns the name unchanged when ABBREVIATE_SCHOOL_NAMES is False."""
    if not ABBREVIATE_SCHOOL_NAMES or not isinstance(name, str):
        return name
    for full, abbr in SCHOOL_NAME_ABBREVIATIONS:
        if full == "The ":
            # Drop a leading "The " only
            name = re.sub(r"^The\s+", "", name)
        else:
            # \b = whole words only, so "Fort" doesn't change "Comfort"
            name = re.sub(rf"\b{re.escape(full)}\b", abbr, name)
    return re.sub(r"\s{2,}", " ", name).strip()


def sort_key(name):
    """Name used for sorting and the letter dividers: lowercase, with a
    leading "The " ignored, so "The University of X" sorts under U."""
    return re.sub(r"^the\s+", "", str(name or "").strip().lower())


def short(name, n):
    """Shorten text to n characters with '…'."""
    name = str(name)
    return name if len(name) <= n else name[:n - 1] + "…"


# ===========================================================================
# 5. LAYOUT BUILDING BLOCKS
# ===========================================================================
def panel(title, *children, style=None):
    """White card with an uppercase title."""
    return html.Div(
        [html.H4(title, style=PANEL_TITLE_STYLE), *children],
        style={**PANEL_STYLE, **(style or {})},
    )


def sort_toggle(component_id, options, value):
    """'Sort:' label followed by inline radio buttons."""
    return [
        html.Span("Sort:", style=SORT_LABEL_STYLE),
        dcc.RadioItems(
            id=component_id,
            options=options,
            value=value,
            inline=True,
            inputStyle=RADIO_INPUT_STYLE,
            labelStyle=RADIO_LABEL_STYLE,
        ),
    ]


def graph(graph_id):
    """A chart with a loading spinner while it updates."""
    return dcc.Loading(dcc.Graph(id=graph_id, config=GRAPH_CONFIG),
                       type=LOADING_TYPE)


# --- Programs dropdown -----------------------------------------------------
def program_options(school_ids, sort_by="name"):
    """Dropdown options for the programs the given schools offer, each showing
    its median earnings. Sorted by name (A–Z) or by earnings (highest first;
    programs without earnings data go last)."""
    programs = programs_for_schools(school_ids)
    if not programs:
        return []
    pay = query(
        f"SELECT program_name, median_earnings FROM Earnings_Data "
        f"WHERE program_name IN ({placeholders(programs)})", programs,
    ).set_index("program_name")["median_earnings"].to_dict()

    rows = [(p, pay.get(p)) for p in programs]
    if sort_by == "earnings":
        rows.sort(key=lambda r: (pd.isna(r[1]), -(r[1] or 0), r[0].lower()))
    else:
        rows.sort(key=lambda r: r[0].lower())

    def label(name, earnings):
        missing = earnings is None or pd.isna(earnings)
        return html.Div(
            [
                html.Span(name, style=PROGRAM_NAME_STYLE),
                html.Span("no earnings data" if missing else money(earnings),
                          style=PROGRAM_NO_EARNINGS_STYLE if missing
                          else PROGRAM_EARNINGS_STYLE),
            ],
            style=PROGRAM_OPTION_STYLE,
        )

    # "search" keeps the dropdown's type-to-filter working on the name
    return [{"label": label(p, e), "value": p, "search": p} for p, e in rows]


# --- School list -----------------------------------------------------------
def tuition_summary(row):
    """Tuition text on the right of a school row. Shows one "Tuition" amount
    when in-state and out-of-state are the same; a missing amount is grayed
    out."""
    def part(text, amount, width):
        color = COLOR_TEXT_MISSING if pd.isna(amount) else COLOR_TEXT_STRONG
        return html.Span(f"{text} {money(amount)}",
                         style={"color": color, "display": "inline-block",
                                "width": width})

    if (pd.notna(row.tuition_in_state)
            and row.tuition_in_state == row.tuition_out_of_state):
        return [part("Tuition", row.tuition_in_state, TUITION_SAME_WIDTH)]
    return [part("In-state", row.tuition_in_state, TUITION_IN_WIDTH),
            part("Out-of-state", row.tuition_out_of_state, TUITION_OUT_WIDTH)]


def group_label(row, sort_by):
    """Divider text for a school: its state, or the first letter of its
    name ("#" for names that start with a number or symbol)."""
    if sort_by == "state":
        return row.state if pd.notna(row.state) and row.state else "Unknown state"
    first = sort_key(row.institution_name)[:1].upper()
    return first if first.isalpha() else "#"


def group_header(text):
    """Letter / state divider row in the school list."""
    return html.Div(text, style=DIVIDER_STYLE)


def school_row(row, checked, stripe=False):
    """One school: a checkbox, name/address/details, and its tuition.
    'stripe' gives every other row a tinted background (see PAGE_CSS)."""
    address = ", ".join(
        str(x) for x in (row.city, row.state, row.zip_code) if pd.notna(x)
    )

    # Degree type, then website / net price calculator links if present
    links = []
    if pd.notna(row.homepage_url) and row.homepage_url:
        links.append(html.A("Website", href=full_url(row.homepage_url),
                            target="_blank"))
    if pd.notna(row.net_price_calculator_url) and row.net_price_calculator_url:
        if links:
            links.append(" · ")
        links.append(html.A("Net price calculator",
                            href=full_url(row.net_price_calculator_url),
                            target="_blank"))
    details = [row.predominant_degree or "—"]
    if links:
        details += [" · ", *links]

    return html.Div(
        [
            dcc.Checklist(
                id={"type": "school-box", "index": int(row.id)},
                options=[{"label": "", "value": "on"}],
                value=["on"] if checked else [],
                inputStyle=SCHOOL_CHECKBOX_STYLE,
            ),
            html.Div(
                [
                    # Abbreviated name; hover shows the full name
                    html.Strong(abbreviate_name(row.institution_name),
                                title=row.institution_name),
                    html.Span(f"  —  {address}", style=SCHOOL_ADDRESS_STYLE),
                    html.Div(details, style=SCHOOL_DETAILS_STYLE),
                ],
                style=SCHOOL_INFO_STYLE,
            ),
            html.Div(tuition_summary(row), style=SCHOOL_TUITION_STYLE),
        ],
        className="school-row stripe" if stripe else "school-row",
        style=SCHOOL_ROW_STYLE,
    )


def school_list_children(states, tuition_only, sort_by, selection):
    """The rows of the school list: schools in the checked states, with a
    divider whenever the letter or state changes. Used by the page layout
    (first draw) and by render_school_list (every redraw)."""
    schools = schools_in_states(states or [], bool(tuition_only))
    if schools.empty:
        return html.Div("No schools match the filters.",
                        style=EMPTY_MESSAGE_STYLE)

    # Sort case-insensitively, ignoring a leading "The"; "state" groups by
    # state, then name within it
    name_key = schools["institution_name"].map(sort_key)
    if sort_by == "state":
        schools = (schools.assign(_state=schools["state"].fillna(""),
                                  _name=name_key)
                          .sort_values(["_state", "_name"]))
    else:
        schools = schools.assign(_name=name_key).sort_values("_name")

    selection = selection or {}
    rows, current, n = [], None, 0
    for r in schools.itertuples():
        group = group_label(r, sort_by)
        if group != current:
            rows.append(group_header(group))
            current, n = group, 0   # restart stripes under each divider
        rows.append(school_row(r, str(int(r.id)) in selection,
                               stripe=n % 2 == 1))
        n += 1
    return rows



# ===========================================================================
# 6. CHART HELPERS
# ===========================================================================
def style_fig(fig):
    """Common look for every chart: same font, light gridlines."""
    fig.update_layout(
        font={"family": FONT_FAMILY, "size": CHART_FONT_SIZE,
              "color": COLOR_TEXT},
        plot_bgcolor=COLOR_PANEL_BG,
        paper_bgcolor=COLOR_PANEL_BG,
        hoverlabel={"font_family": FONT_FAMILY},
    )
    fig.update_yaxes(gridcolor=COLOR_GRID, zeroline=False)
    fig.update_xaxes(showgrid=False)
    return fig


def empty_fig(message, height=TUITION_CHART_HEIGHT):
    """Blank chart with a gray message in the middle."""
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False,
                       font={"size": CHART_EMPTY_FONT_SIZE,
                             "color": COLOR_TEXT_FAINT})
    fig.update_layout(xaxis={"visible": False}, yaxis={"visible": False},
                      height=height, plot_bgcolor=COLOR_PANEL_BG,
                      paper_bgcolor=COLOR_PANEL_BG,
                      margin={"l": 10, "r": 10, "t": 10, "b": 10})
    return fig


def padded(series, frac=0.12):
    """Axis range with room so edge bubbles and labels aren't cut off."""
    lo, hi = series.min(), series.max()
    span = (hi - lo) or max(hi * 0.2, 1000)
    return [max(lo - span * frac, 0), hi + span * frac]


def place_labels(xs, ys, labels, rel_sizes, x_range, y_range,
                 width_px=1000, height_px=440):
    """Pick top/bottom/right/left for each bubble label so labels overlap
    each other and other bubbles as little as possible (greedy, in pixels)."""
    def to_px(x, y):
        return ((x - x_range[0]) / (x_range[1] - x_range[0]) * width_px,
                (y - y_range[0]) / (y_range[1] - y_range[0]) * height_px)

    pts = [to_px(x, y) for x, y in zip(xs, ys)]
    # Approximate bubble radius in px (area scales with school count)
    radii = [max(BUBBLE_MIN_PX / 2, BUBBLE_MAX_PX / 2 * (r ** 0.5))
             for r in rel_sizes]
    placed, result = [], []

    def overlap(a, b):
        """Overlapping area of two boxes (x0, y0, x1, y1)."""
        return (max(0, min(a[2], b[2]) - max(a[0], b[0]))
                * max(0, min(a[3], b[3]) - max(a[1], b[1])))

    for (px, py), r, text in zip(pts, radii, labels):
        w, h = 6.2 * len(text), 14            # rough label size in px
        options = {
            "top center": (px - w / 2, py + r + 2, px + w / 2, py + r + 2 + h),
            "bottom center": (px - w / 2, py - r - 2 - h, px + w / 2,
                              py - r - 2),
            "middle right": (px + r + 3, py - h / 2, px + r + 3 + w,
                             py + h / 2),
            "middle left": (px - r - 3 - w, py - h / 2, px - r - 3,
                            py + h / 2),
        }
        best, best_cost = "top center", None
        for k, (pos, box) in enumerate(options.items()):
            cost = sum(overlap(box, b) for b in placed)
            cost += sum(overlap(box, (qx - qr, qy - qr, qx + qr, qy + qr))
                        for (qx, qy), qr in zip(pts, radii))
            # keep labels inside the plot
            if box[0] < 0 or box[2] > width_px or box[1] < 0 \
                    or box[3] > height_px:
                cost += 5000
            cost += k * 5          # mild preference for top, then bottom
            if best_cost is None or cost < best_cost:
                best, best_cost = pos, cost
        placed.append(options[best])
        result.append(best)
    return result


# ===========================================================================
# 7. APP AND PAGE LAYOUT
# ===========================================================================
app = Dash(__name__, title=APP_TITLE)

# Page template with PAGE_CSS added. (Kept in the script, instead of an
# assets/ folder, so it works in Colab.)
app.index_string = (
    "<!DOCTYPE html>\n<html>\n<head>\n"
    "{%metas%}<title>{%title%}</title>{%favicon%}{%css%}\n"
    "<style>" + PAGE_CSS + "</style>\n"
    "</head>\n<body>\n{%app_entry%}\n"
    "<footer>{%config%}{%scripts%}{%renderer%}</footer>\n"
    "</body>\n</html>"
)

# ---------------------------------------------------------------------------
# The page is built by a function (serve_layout) instead of once, because
# Dash calls the function on every page load. That lets each visit start
# with a fresh Shuffle (SHUFFLE_ON_LOAD) already filled in. (Running the
# Shuffle callback after the page loads would race the other start-up
# callbacks, which can clear its checkboxes.)
# ---------------------------------------------------------------------------
def serve_layout():
    """Build the whole page with its starting selections."""
    # --- Starting selections -----------------------------------------------
    if SHUFFLE_ON_LOAD:
        start_states, start_selection, start_options, start_programs = (
            shuffle_selection(DEFAULT_TUITION_ONLY))
    else:
        start_states = ALL_STATES[:DEFAULT_STATES_CHECKED]
        start_selection, start_options, start_programs = {}, [], []

    # --- Header ----------------------------------------------------------------
    header = html.Div(
        [
            html.H1(APP_TITLE, style=HEADER_TITLE_STYLE),
            html.Div(APP_SUBTITLE, style=HEADER_SUBTITLE_STYLE),
        ],
        style=HEADER_STYLE,
    )

    # --- Filters panel (states, tuition filter, programs) ----------------------
    filters_panel = panel(
        "Filters",
        html.Label("States", style=FIELD_LABEL_STYLE),
        html.Div(
            [
                html.Button("All", id="states-all", n_clicks=0, className="btn"),
                html.Button("None", id="states-none", n_clicks=0, className="btn"),
            ],
            style=BUTTON_ROW_STYLE,
        ),
        dcc.Checklist(
            id="state-checklist",
            options=[{"label": s, "value": s} for s in ALL_STATES],
            value=start_states,
            inline=True,
            inputStyle=RADIO_INPUT_STYLE,
            labelStyle=STATE_LABEL_STYLE,
            style=STATE_LIST_STYLE,
        ),
        dcc.Checklist(
            id="tuition-only",
            options=[{"label": " Only schools with tuition listed "
                               "(in-state or out-of-state)",
                      "value": "yes"}],
            value=["yes"] if DEFAULT_TUITION_ONLY else [],
            style=TUITION_FILTER_STYLE,
        ),
        html.Div(
            [
                html.Label("Programs (from checked schools)",
                           style=FIELD_LABEL_STYLE),
                html.Div(
                    sort_toggle("program-sort",
                                [{"label": "Name", "value": "name"},
                                 {"label": "Earnings", "value": "earnings"}],
                                "name"),
                    style=INLINE_GROUP_STYLE,
                ),
            ],
            style=LABEL_AND_SORT_STYLE,
        ),
        dcc.Dropdown(
            id="program-dropdown",
            options=start_options,  # then kept up to date by
            value=start_programs,   # update_program_options()
            multi=True,
            placeholder="Check schools, then pick programs…",
            maxHeight=DROPDOWN_MENU_HEIGHT,
            optionHeight=DROPDOWN_OPTION_HEIGHT,
            style=DROPDOWN_STYLE,
        ),
    )

    # --- Schools panel (toolbar + list) ----------------------------------------
    schools_panel = panel(
        "Schools",
        html.Div(
            [
                html.Span(id="school-count", style=COUNT_STYLE),
                html.Button("Check all", id="schools-all", n_clicks=0,
                            className="btn"),
                html.Button("Clear", id="schools-none", n_clicks=0,
                            className="btn"),
                html.Button("🔀 Shuffle", id="shuffle", n_clicks=0,
                            className="btn primary",
                            title=f"Pick {SHUFFLE_SCHOOLS} random schools and "
                                  f"{SHUFFLE_PROGRAMS} programs"),
                html.Div(
                    sort_toggle("school-sort",
                                [{"label": "Name", "value": "name"},
                                 {"label": "State", "value": "state"}],
                                "name"),
                    style=SCHOOL_SORT_STYLE,
                ),
            ],
            style=SCHOOL_TOOLBAR_STYLE,
        ),
        # Drawn here too (not only by its callback) so the starting checked
        # boxes exist before the "which schools are checked" callback first
        # runs; otherwise it would see an empty list and clear everything
        html.Div(school_list_children(start_states, DEFAULT_TUITION_ONLY,
                                      "name", start_selection),
                 id="school-list", className="scroll-box",
                 style=SCHOOL_LIST_STYLE),
        # {school_id: True} for every checked school
        dcc.Store(id="selection", data=start_selection),
        # Bumped by Shuffle so the school list redraws even when the checked
        # states don't change
        dcc.Store(id="list-refresh", data=0),
    )

    # --- Tuition chart and map panels ------------------------------------------
    tuition_panel = panel("Tuition of checked schools (in-state / out-of-state)",
                          graph("tuition-chart"))

    map_panel = panel(
        "Map",
        html.Div("Dots colored by tuition, following the \"Tuition used\" "
                 "choice in the salary chart", style=CAPTION_STYLE),
        graph("school-map"),
    )

    # --- Salary vs. tuition panel ----------------------------------------------
    bubble_panel = panel(
        "Salary vs. tuition of selected programs",
        html.Div(
            [
                html.Span("Tuition used:", style=SORT_LABEL_STYLE),
                dcc.RadioItems(
                    id="tuition-basis",
                    options=[
                        {"label": "In-state if listed, else out-of-state",
                         "value": "any"},
                        {"label": "In-state", "value": "in"},
                        {"label": "Out-of-state", "value": "out"},
                    ],
                    value="any",
                    inline=True,
                    inputStyle=RADIO_INPUT_STYLE,
                    labelStyle=RADIO_LABEL_WIDE_STYLE,
                ),
            ],
            style=BASIS_TOOLBAR_STYLE,
        ),
        html.Div("Bubble size = number of checked schools offering the program "
                 "· color = salary ÷ tuition (value for money)",
                 style=CAPTION_STYLE),
        graph("earnings-scatter"),
        html.Div(id="bubble-note", style=CAPTION_STYLE),
    )

    # --- Whole page ------------------------------------------------------------
    return html.Div(
        style=PAGE_STYLE,
        children=[
            header,
            html.Div([filters_panel, schools_panel],
                     style={**GRID_ROW_STYLE, "gridTemplateColumns": ROW1_COLUMNS}),
            html.Div([tuition_panel, map_panel],
                     style={**GRID_ROW_STYLE, "gridTemplateColumns": ROW2_COLUMNS}),
            bubble_panel,
        ],
    )


# Note: the function itself, not serve_layout(), so it runs on every load
app.layout = serve_layout


# ===========================================================================
# 8. CALLBACKS
# ===========================================================================

# ---------------------------------------------------------------------------
# 8a. States: All / None buttons
# ---------------------------------------------------------------------------
@app.callback(
    Output("state-checklist", "value"),
    Input("states-all", "n_clicks"),
    Input("states-none", "n_clicks"),
    prevent_initial_call=True,
)
def select_all_states(_all, _none):
    return ALL_STATES if ctx.triggered_id == "states-all" else []


# ---------------------------------------------------------------------------
# 8b. Shuffle button
# ---------------------------------------------------------------------------
@app.callback(
    Output("state-checklist", "value", allow_duplicate=True),
    Output("selection", "data", allow_duplicate=True),
    Output("program-dropdown", "options", allow_duplicate=True),
    Output("program-dropdown", "value", allow_duplicate=True),
    Output("list-refresh", "data"),
    Input("shuffle", "n_clicks"),
    State("tuition-only", "value"),
    State("program-sort", "value"),
    State("list-refresh", "data"),
    prevent_initial_call=True,
)
def shuffle(_n, tuition_only, program_sort, refresh):
    """Check SHUFFLE_SCHOOLS random schools (and their states) and select
    SHUFFLE_PROGRAMS programs they offer."""
    states, selection, options, chosen = shuffle_selection(
        bool(tuition_only), program_sort)
    # Send the options with the picks: the dropdown drops any selected value
    # that isn't in its options list yet
    return states, selection, options, chosen, (refresh or 0) + 1


# ---------------------------------------------------------------------------
# 8c. School list: draw it, Check all / Clear, track which are checked
# ---------------------------------------------------------------------------
@app.callback(
    Output("school-list", "children"),
    Input("state-checklist", "value"),
    Input("tuition-only", "value"),
    Input("school-sort", "value"),
    Input("list-refresh", "data"),
    State("selection", "data"),
)
def render_school_list(states, tuition_only, sort_by, _refresh, selection):
    """Redraw the school list when the filters or sort change, or after a
    Shuffle. Boxes that were checked stay checked as long as the school is
    still listed."""
    return school_list_children(states, tuition_only, sort_by, selection)


@app.callback(
    Output({"type": "school-box", "index": ALL}, "value"),
    Input("schools-all", "n_clicks"),
    Input("schools-none", "n_clicks"),
    State({"type": "school-box", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def check_all_boxes(_all, _none, ids):
    value = [] if ctx.triggered_id == "schools-none" else ["on"]
    return [value for _ in ids]


@app.callback(
    Output("selection", "data"),
    Output("school-count", "children"),
    Input({"type": "school-box", "index": ALL}, "value"),
    State({"type": "school-box", "index": ALL}, "id"),
)
def collect_selection(values, ids):
    """Store which schools are checked; every chart reads this store."""
    selection = {str(i["index"]): True for i, v in zip(ids, values) if v}
    count = f"{len(selection):,} of {len(ids):,} school(s) checked"
    return selection, count


# ---------------------------------------------------------------------------
# 8d. Programs dropdown
# ---------------------------------------------------------------------------
@app.callback(
    Output("program-dropdown", "options"),
    Output("program-dropdown", "value"),
    Input("selection", "data"),
    Input("program-sort", "value"),
    State("program-dropdown", "value"),
)
def update_program_options(selection, sort_by, selected):
    """Only list programs offered by the checked schools (with their
    earnings), and drop any selected program none of them offers anymore."""
    school_ids = [int(k) for k in (selection or {})]
    options = program_options(school_ids, sort_by)
    offered = {o["value"] for o in options}
    still_valid = [p for p in (selected or []) if p in offered]
    return options, still_valid


# ---------------------------------------------------------------------------
# 8e. Tuition bar chart
# ---------------------------------------------------------------------------
@app.callback(
    Output("tuition-chart", "figure"),
    Input("selection", "data"),
)
def update_tuition_chart(selection):
    """One bar per checked school showing all the tuition it has:
        both amounts -> in-state with the out-of-state extra stacked on top
                        (full bar = out-of-state tuition)
        one amount   -> just that bar
        same amount  -> one "Tuition" bar"""
    school_ids = [int(k) for k in (selection or {})]
    schools = schools_by_id(school_ids)

    # Split each school's tuition into the three stacked parts
    bars = schools.copy()
    has_in = bars["tuition_in_state"].notna()
    has_out = bars["tuition_out_of_state"].notna()
    same = has_in & (bars["tuition_in_state"] == bars["tuition_out_of_state"])
    both = has_in & has_out & ~same

    bars["in_part"] = bars["tuition_in_state"].where(has_in & ~same, 0)
    bars["out_part"] = bars["tuition_out_of_state"].where(has_out & ~same, 0)
    bars.loc[both, "out_part"] = (
        bars.loc[both, "tuition_out_of_state"]
        - bars.loc[both, "tuition_in_state"]
    ).clip(lower=0)
    bars["same_part"] = bars["tuition_in_state"].where(same, 0)
    bars["height"] = bars["in_part"] + bars["out_part"] + bars["same_part"]
    bars["out_note"] = both.map({True: "Out-of-state total",
                                 False: "Out-of-state"})
    bars = bars[bars["height"] > 0]

    if schools.empty:
        return empty_fig("Check schools to compare tuition")
    if bars.empty:
        return empty_fig("No tuition data for the checked schools")

    bars = bars.sort_values("height", ascending=False).head(MAX_BARS)
    # Plot by id (two schools can share a name) and label with a shortened
    # name; the full name is in the hover.
    bars["x"] = bars["id"].astype(str)

    fig = go.Figure([
        go.Bar(
            name="In-state",
            x=bars["x"],
            y=bars["in_part"],
            marker_color=COLOR_IN_STATE,
            customdata=bars["institution_name"],
            hovertemplate=("<b>%{customdata}</b><br>In-state: "
                           "$%{y:,.0f}<extra></extra>"),
        ),
        go.Bar(
            name="Out-of-state",
            x=bars["x"],
            y=bars["out_part"],
            marker_color=COLOR_OUT_STATE,
            customdata=bars[["tuition_out_of_state", "out_note",
                             "institution_name"]],
            hovertemplate=("<b>%{customdata[2]}</b><br>%{customdata[1]}: "
                           "$%{customdata[0]:,.0f}<extra></extra>"),
        ),
        go.Bar(
            name="Tuition (same in/out of state)",
            x=bars["x"],
            y=bars["same_part"],
            marker_color=COLOR_SAME_TUITION,
            customdata=bars["institution_name"],
            hovertemplate=("<b>%{customdata}</b><br>Tuition: "
                           "$%{y:,.0f}<extra></extra>"),
        ),
    ])
    title = (f"Top {MAX_BARS} by tuition shown"
             if len(bars) == MAX_BARS and len(schools) > MAX_BARS else None)
    fig.update_layout(
        barmode="stack",
        title=title,
        height=TUITION_CHART_HEIGHT,
        yaxis={"title": "Tuition (USD)", "tickprefix": "$",
               "tickformat": ",.0f"},
        xaxis={"tickangle": -35, "tickmode": "array",
               "tickvals": bars["x"],
               "ticktext": [short(abbreviate_name(n), BAR_LABEL_CHARS)
                            for n in bars["institution_name"]]},
        legend={"orientation": "h", "y": 1.1, "x": 0,
                "traceorder": "normal"},
        bargap=BAR_GAP,
        barcornerradius=BAR_CORNER_RADIUS,
        margin={"l": 60, "r": 10, "t": 50 if title else 30, "b": 110},
    )
    return style_fig(fig)


# ---------------------------------------------------------------------------
# 8f. Map
# ---------------------------------------------------------------------------
@app.callback(
    Output("school-map", "figure"),
    Input("selection", "data"),
    Input("tuition-basis", "value"),
)
def update_map(selection, basis):
    """Checked schools on a US map, colored by tuition. Uses the same
    "Tuition used" choice as the salary vs. tuition chart."""
    basis = basis or "any"
    schools = schools_by_id([int(i) for i in (selection or {})])
    geo = schools.dropna(subset=["latitude", "longitude"]).copy()
    if geo.empty:
        return empty_fig("Check schools to see them on the map",
                         height=MAP_HEIGHT)

    # Tuition used for each dot's color
    if basis == "in":
        geo["cost"] = geo["tuition_in_state"]
    elif basis == "out":
        geo["cost"] = geo["tuition_out_of_state"]
    else:
        geo["cost"] = geo["tuition_in_state"].fillna(geo["tuition_out_of_state"])

    # Hover text
    geo["place"] = geo["city"].fillna("") + ", " + geo["state"].fillna("")
    geo["in_txt"] = geo["tuition_in_state"].map(money)
    geo["out_txt"] = geo["tuition_out_of_state"].map(money)
    hover = ("<b>%{customdata[0]}</b><br>%{customdata[1]}<br>"
             "In-state: %{customdata[2]}<br>"
             "Out-of-state: %{customdata[3]}<extra></extra>")
    cols = ["institution_name", "place", "in_txt", "out_txt"]
    dot_outline = {"width": 1, "color": COLOR_WHITE}

    priced = geo[geo["cost"].notna()]
    unpriced = geo[geo["cost"].isna()]
    fig = go.Figure()

    # Gray dots: no tuition for the chosen basis
    if not unpriced.empty:
        fig.add_trace(go.Scattergeo(
            lat=unpriced["latitude"], lon=unpriced["longitude"],
            mode="markers", name="No tuition listed",
            marker={"size": MAP_NO_DATA_DOT_SIZE, "color": COLOR_NO_DATA,
                    "opacity": MAP_NO_DATA_DOT_OPACITY, "line": dot_outline},
            customdata=unpriced[cols], hovertemplate=hover,
        ))

    # Colored dots; most expensive drawn last so they sit on top
    if not priced.empty:
        priced = priced.sort_values("cost")
        fig.add_trace(go.Scattergeo(
            lat=priced["latitude"], lon=priced["longitude"],
            mode="markers", name=MAP_BASIS_LABEL[basis], showlegend=False,
            marker={
                "size": MAP_DOT_SIZE, "opacity": MAP_DOT_OPACITY,
                "color": priced["cost"], "colorscale": COST_SCALE,
                "line": {**dot_outline, "width": MAP_DOT_OUTLINE_WIDTH},
                "showscale": True,
                "colorbar": {"title": {"text": MAP_BASIS_LABEL[basis],
                                       "side": "top"},
                             "tickprefix": "$", "tickformat": ",.0f",
                             "thickness": MAP_COLORBAR_THICKNESS,
                             "len": 0.6, "x": 1.0, "outlinewidth": 0},
            },
            customdata=priced[cols], hovertemplate=hover,
        ))

    fig.update_geos(scope="usa", landcolor=COLOR_MAP_LAND,
                    subunitcolor=COLOR_MAP_BORDERS, showlakes=True,
                    lakecolor=COLOR_MAP_LAKES, bgcolor=COLOR_TRANSPARENT)
    fig.update_layout(
        height=MAP_HEIGHT,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        font={"family": FONT_FAMILY, "color": COLOR_TEXT},
        hoverlabel={"font_family": FONT_FAMILY},
        showlegend=not unpriced.empty,
        legend={"orientation": "h", "x": 0, "y": 0, "yanchor": "bottom",
                "bgcolor": COLOR_LEGEND_BG},
    )
    return fig


# ---------------------------------------------------------------------------
# 8g. Salary vs. tuition bubble chart
# ---------------------------------------------------------------------------
@app.callback(
    Output("earnings-scatter", "figure"),
    Output("bubble-note", "children"),
    Input("selection", "data"),
    Input("program-dropdown", "value"),
    Input("tuition-basis", "value"),
)
def update_bubble_chart(selection, programs, basis):
    """One bubble per selected program:
        x = average tuition at the checked schools offering it
        y = median earnings
        size = how many checked schools offer it
        color = salary ÷ tuition"""
    school_ids = [int(i) for i in (selection or {})]
    programs = programs or []
    basis = basis or "any"
    col = {"any": "tuition_any", "in": "tuition_in", "out": "tuition_out"}[basis]

    if not programs:
        return empty_fig("Select programs to compare salary and tuition",
                         height=BUBBLE_CHART_HEIGHT), ""

    # Programs that can't be placed are listed under the chart
    df = program_value(school_ids, programs)
    plotted = (df.dropna(subset=["median_earnings", col])
               if not df.empty else df)
    skipped = sorted(set(programs) - set(plotted.get("program_name", [])))
    note = (f"Not shown ({len(skipped)}), no earnings or tuition data for "
            f"this view: {', '.join(skipped)}" if skipped else "")
    if plotted.empty:
        return empty_fig("No earnings or tuition data for these programs",
                         height=BUBBLE_CHART_HEIGHT), note

    d = plotted.copy()
    d["tuition"] = d[col]
    d["value"] = d["median_earnings"] / d["tuition"]
    d = d.sort_values("tuition").reset_index(drop=True)

    # Axis ranges and label positions
    max_count = max(d["school_count"].max(), 1)
    x_range = padded(d["tuition"])
    y_range = padded(d["median_earnings"], 0.18)
    labels = d["program_name"].map(lambda n: short(n, BUBBLE_LABEL_CHARS))
    d["label_pos"] = place_labels(d["tuition"], d["median_earnings"], labels,
                                  d["school_count"] / max_count,
                                  x_range, y_range)

    fig = go.Figure(go.Scatter(
        x=d["tuition"],
        y=d["median_earnings"],
        mode="markers+text",
        text=labels,
        textposition=d["label_pos"],
        textfont={"size": BUBBLE_LABEL_FONT_SIZE, "color": COLOR_TEXT},
        marker={
            "size": d["school_count"],
            "sizemode": "area",
            "sizeref": 2.0 * max_count / (BUBBLE_MAX_PX ** 2),
            "sizemin": BUBBLE_MIN_PX,
            "color": d["value"],
            "colorscale": VALUE_SCALE,
            "showscale": True,
            "colorbar": {"title": {"text": "Salary ÷<br>tuition",
                                   "side": "top"},
                         "ticksuffix": "×",
                         "thickness": BUBBLE_COLORBAR_THICKNESS,
                         "len": 0.75, "outlinewidth": 0},
            "opacity": BUBBLE_OPACITY,
            "line": {"width": BUBBLE_OUTLINE_WIDTH, "color": COLOR_WHITE},
        },
        customdata=d[["program_name", "credential_level", "school_count",
                      "value"]],
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "%{customdata[1]}<br>"
            "Median earnings: $%{y:,.0f}<br>"
            f"{BUBBLE_BASIS_LABEL[basis]}: " "$%{x:,.0f}<br>"
            f"Offered at %{{customdata[2]}} of {len(school_ids)} "
            "checked schools<br>"
            "Salary ÷ tuition: %{customdata[3]:.1f}×<extra></extra>"
        ),
        cliponaxis=False,
    ))

    # Quadrant lines at the median tuition and salary, with corner labels
    if len(d) >= 3:
        line = {"dash": "dot", "color": COLOR_QUADRANT_LINE, "width": 1}
        fig.add_vline(x=d["tuition"].median(), line=line)
        fig.add_hline(y=d["median_earnings"].median(), line=line)
        for x, y, xa, ya, text, color in QUADRANT_LABELS:
            fig.add_annotation(
                x=x, y=y, xref="x domain", yref="y domain",
                xanchor=xa, yanchor=ya, text=text, showarrow=False,
                font={"size": QUADRANT_FONT_SIZE, "color": color},
                bgcolor=COLOR_ANNOTATION_BG,
            )

    fig.update_layout(
        height=BUBBLE_CHART_HEIGHT,
        xaxis={"title": BUBBLE_BASIS_LABEL[basis]
                        + " at checked schools offering it",
               "tickprefix": "$", "tickformat": ",.0f",
               "range": x_range, "zeroline": False},
        yaxis={"title": "Median earnings", "tickprefix": "$",
               "tickformat": ",.0f", "range": y_range},
        margin={"l": 70, "r": 20, "t": 20, "b": 60},
        showlegend=False,
    )
    style_fig(fig)
    fig.update_xaxes(showgrid=True, gridcolor=COLOR_GRID_LIGHT)
    return fig, note


# ===========================================================================
# 9. RUN
# ===========================================================================
# Colab: "external" prints a link that opens the dashboard in its own tab,
# which is more responsive than the small inline frame. Use
# jupyter_mode="inline" to show it under the cell instead.
# Outside a notebook, use:  app.run(debug=True)
app.run(jupyter_mode="external", debug=False)
