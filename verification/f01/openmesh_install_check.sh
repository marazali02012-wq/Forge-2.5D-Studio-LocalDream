#!/bin/bash
# Reproduces the Kaggle session's openmesh install (F01.10 root cause, 2026-11-29) in a fresh
# CPython 3.10 venv with pip-installed cmake first on PATH, the way the session builds it:
#   1) default (isolated) build  -> fails: the venv's cmake wrapper cannot import its module
#   2) --no-build-isolation       -> builds and imports
# --no-cache-dir: a wheel built earlier would otherwise be reused and hide the failure.
# Usage: openmesh_install_check.sh PYTHON3.10 WORK_DIR
set -u
PY=$1; W=$2
rm -rf "$W" && "$PY" -m venv "$W/venv" && V="$W/venv"
"$V/bin/python" -m pip install -q --upgrade pip==25.3 setuptools wheel cmake==3.31.6 numpy==1.26.4
export PATH="$V/bin:$PATH"
"$V/bin/python" -m pip install --no-cache-dir openmesh==1.2.1 > "$W/isolated.log" 2>&1; echo "isolated build exit=$?"
grep -m1 -o "No module named 'cmake'" "$W/isolated.log"
"$V/bin/python" -m pip install --no-cache-dir --no-build-isolation openmesh==1.2.1 > "$W/no_isolation.log" 2>&1; echo "no-isolation build exit=$?"
"$V/bin/python" -c "import openmesh; openmesh.TriMesh(); print('openmesh import ok')"
