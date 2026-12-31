"""Helpers to build and run one HGS case. Importable (no digits in name)."""
import shutil
import subprocess
from pathlib import Path
from string import Template

import pandas as pd

import config

#outputs for individual cases, used by convert_to_vtu
def make_case(i: int, params: dict) -> Path:
    """Create sweep/case_XXX with grok file, batch.pfx and shared inputs."""
    case = config.BASE / config.case_name(i)
    case.mkdir(parents = True, exist_ok = True)

    template = Template(config.TEMPLATE_FILE.read_text())
    # safe_substitute leaves unknown $tokens alone instead of raising
    values = {k: f"{v:.4f}" for k, v in params.items()}

    #new addition 12/31 for restart directory
    #i've created this for the steady state inputs to transient runs
    restart_dir = f'../../sweep_0/{config.case_name(i)}'
    grok_text = template.safe_substitute(
        case_id = i, restart_dir = restart_dir, **values
    )

    (case / f"{config.PREFIX}.grok").write_text(grok_text)

    # HGS finds the problem name through batch.pfx
    (case / "batch.pfx").write_text(config.PREFIX + "\n")

    for name in config.SUPPORT_FILES:
        shutil.copy(config.ROOT / name, case / name)
    return case

#run the simulation for one case, return status
def run_case(args):
    """Build and run one case. Never raises; returns a status tuple."""
    i, params = args
    try:
        case = make_case(i, params)
        with open(case / "run.log", "w") as log:
            subprocess.run([config.GROK_EXE], cwd=case, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
            subprocess.run([config.PHGS_EXE], cwd=case, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
        if case.parent != config.BASE_INIT:
            convert_to_vtu(case)
        return i, params, "ok"
    except subprocess.CalledProcessError as e:
        return i, params, f"failed (exit {e.returncode})"
    except Exception as e:  # missing exe, bad path, etc.
        return i, params, f"error: {e}"

#manifest tells you what cases exist and their run status, if known, also lse
def write_manifest(statuses=None) -> Path:
    """manifest.csv maps case folder -> all four elevations (and run status if known)."""
    df = pd.DataFrame(config.CASES)
    df.insert(0, "case", [config.case_name(i) for i in range(len(config.CASES))])
    if statuses:
        df["status"] = df["case"].map(statuses)
    config.BASE.mkdir(parents = True, exist_ok=True)
    path = config.BASE / "manifest.csv"
    df.to_csv(path, index=False)
    return path

#convewrt for tecpolot outputs
def convert_to_vtu(case: Path) -> None:
    """Run hgs2vtu in the case folder unless .vtu files already exist."""
    if any(case.glob(config.VTU_GLOB)):
        return
    with open(case / "hgs2vtu.log", "w") as log:
        subprocess.run(config.HGS2VTU_CMD, cwd=case, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    if not any(case.glob(config.VTU_GLOB)):
        raise RuntimeError("hgs2vtu ran but produced no .vtu files (see hgs2vtu.log)")