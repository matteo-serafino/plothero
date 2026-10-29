"""Shared helpers for the walkthrough scripts: download and load the dataset.

The data is the UCI Individual Household Electric Power Consumption dataset:
one measurement per minute from a house near Paris, December 2006 to
November 2010, about 2 million samples per channel.
https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption
"""

import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

DATA_URL = "https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip"
HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
OUTPUT_DIR = HERE / "output"
ZIP_PATH = DATA_DIR / "household_power_consumption.zip"


def load_household_power() -> pd.DataFrame:
    """Download (once) and parse the dataset into a DataFrame indexed by timestamp.

    Rows with missing values (about 1.25% of the dataset, marked ``?`` in the
    file) are dropped: NaN isn't valid JSON, so plothero can't send it to the
    browser.
    """
    DATA_DIR.mkdir(exist_ok=True)
    if not ZIP_PATH.exists():
        print("Downloading about 20 MB from the UCI repository...")
        urllib.request.urlretrieve(DATA_URL, ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH) as archive, archive.open("household_power_consumption.txt") as f:
        df = pd.read_csv(f, sep=";", na_values="?", low_memory=False)
    df.index = pd.to_datetime(df.pop("Date") + " " + df.pop("Time"), format="%d/%m/%Y %H:%M:%S")
    df.index.name = "timestamp"
    return df.dropna()
