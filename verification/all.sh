#!/bin/bash
# From the repository root. Raw CSV and generated translation units stay under build/.
set -eu -o pipefail
bash verification/quick.sh --full
python3 architecture/baseline.py
python3 verification/scheduled.py
python3 architecture/study.py
python3 verification/frozen.py
python3 verification/extra.py
python3 architecture/activity.py
python3 experiments/run.py screen
python3 experiments/run.py final
MPLCONFIGDIR="$PWD/build/mpl" "${PLOT_PYTHON:-.venv/bin/python}" experiments/report.py
sha256sum --check --quiet results.sha256
