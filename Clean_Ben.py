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
import plotly.graph_objects as go
import random                     # Random numbers
import requests                   # HTTP Requests/API stuff
import re                         # RegEx for sanitization
import sqlite3                    # SQL database stuff
import subprocess                 # Subprocess stuff
import time                       # Time stuff

!pip install -q dash
from dash import Dash, Input, Output, dcc, html
#====================================================================
