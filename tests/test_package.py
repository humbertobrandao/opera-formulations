"""The package imports and its command line runs."""

import subprocess
import sys

import opf


def test_version_is_set():
    assert opf.__version__.count(".") == 2


def test_env_command_runs():
    out = subprocess.run([sys.executable, "-m", "opf", "env"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "solver highs" in out.stdout


def test_smoke_command_runs_on_highs():
    out = subprocess.run([sys.executable, "-m", "opf", "smoke", "--solvers", "highs"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "PASS highs" in out.stdout


def test_unknown_backend_fails():
    out = subprocess.run([sys.executable, "-m", "opf", "smoke", "--solvers", "nosuch"],
                         capture_output=True, text=True)
    assert out.returncode == 1
