"""Execute one or all of the replication notebooks from the extracted folder."""
import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
FOLDERS = {"1": "Study 1 - Simulation", "2": "Study 2 - Archival", "3": "Study 3 - Experiment"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", nargs="?", default="all", choices=("all", *FOLDERS))
    choice = parser.parse_args().study
    if sys.version_info[:2] != (3, 12):
        parser.error("Use Python 3.12. See README.md for setup.")
    subfolders = FOLDERS.values() if choice == "all" else (FOLDERS[choice],)
    for name in subfolders:
        study = ROOT / name
        subprocess.run([sys.executable, "-IB", str(study / "scripts/run_notebook.py")], cwd=study, check=True)


if __name__ == "__main__":
    main()
