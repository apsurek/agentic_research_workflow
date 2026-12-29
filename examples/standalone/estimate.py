"""Compute the arithmetic mean of the supplied observations."""
import csv
from decimal import Decimal
from pathlib import Path
from statistics import mean
import sys

with Path(sys.argv[1]).open(newline="") as stream:
    values = [Decimal(row["value"]) for row in csv.DictReader(stream)]
if not values or not all(value.is_finite() for value in values):
    raise ValueError("Expected finite observations")
Path("mean.tex").write_text(f"{mean(values):.2f}\n")
