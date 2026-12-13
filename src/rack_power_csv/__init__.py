"""Write the current power use of every rack on the MGHPCC energy portal to CSV."""

from importlib.metadata import version

DISTRIBUTION = "rack-power-csv"
__version__ = version(DISTRIBUTION)
PROGRAM = f"{DISTRIBUTION} {__version__}"
