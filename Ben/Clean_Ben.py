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
