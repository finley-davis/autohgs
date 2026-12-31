"""Shared settings. Every other script imports from here so nothing drifts."""
from pathlib import Path
import numpy as np

# *************** paths *************** *************** ***************
ROOT = Path(__file__).resolve().parent
BASE_INIT = ROOT / "sweep_0" # one subfolder per case lives here; this is for the inital conditions sweep
BASE = ROOT / "sweep" #this is for transient runs
FIG_DIR = ROOT / "figures" #figures from 02_postprocess.py and 03_difference_map.py
RESULTS_DIR = ROOT / "results" # summary CSVs, difference maps, and the lhs_design.csv
TEMPLATE_FILE = ROOT / "template.grok" #template file for the HGS model, uses the ${var} syntax for the sampled variables

# *************** HGS *************** *************** ***************
#prefix has to match my grok name
PREFIX = "template" # contents of batch.pfx; <PREFIX>.grok
GROK_EXE = "grok.exe"#run grok
PHGS_EXE = "phgs.exe" #run phgs

#files grok reads, theyc ome from zoom
#need to change this if adding file (ex: adding tides surge.txt)
SUPPORT_FILES = [
    "x_cor.txt",
    "y_cor.txt",
    "tides.txt",
    "tides_surge.txt",
    "fin_lse_output_times.txt",
    "td.mprops",
    "td.oprops",
]

# *************** sweep *************** *************** ***************
# Elevations (m) written into the "Elevation from xz pairs" block of the grok.
# Baseline values from my original sim. (t_hump)
BASE_VALUES = {
    "z_creek": 0.90, # x = -20
    "z_marsh": 0.98, # x = 100
    "z_trans": 0.96, # x = 200
    "z_upland": 1.03, # x = 250
}

# Latin hypercube sampling: only these zones vary, the rest stay at BASE_VALUES (creek and upland). The ranges are the min and max of the sampled values
# (low, high) in meterss - can edit these ranges, but these are realistic for Virgina forest based on Tyler's paper
BOUNDS = {
    "z_marsh": (0.96, 0.99),
    "z_trans": (0.95, 1.01),
}

N_SAMPLES = 20 # number of cases (one full model run each)
SEED = 322 # my seed i like 322

"""LHS (Latin Hypercube Sampling): split each range into N equal bins, pick one random point per bin,
   then shuffle the bins independently for each variable

   (McKay, Beckman & Conover, 1979)

   """

#get a random number generator with a fixed seed for reproducibility (my 322)
_rng = np.random.default_rng(SEED)
#init columns for each var., 
_columns = {}
#for each name and its (lo, hi) bounds, generate N_SAMPLES random values in that range, one per bin, then shuffle
#so for 'z_marsh' w bounds (0.96, 0.99), we get 20 random values in [0.96, 0.99], one per bin, then shuffle them
for _name, (_lo, _hi) in BOUNDS.items():
    #bins computed by aranging number of samples, adding a random number in [0, 1) to each bin, then dividing by N_SAMPLES to get a value in [0, 1)
    _bins = (np.arange(N_SAMPLES) + _rng.random(N_SAMPLES)) / N_SAMPLES
    #now, take the random bins, scale them to the range (_lo, _hi), and store in _columns[_name]
    _columns[_name] = _lo + _rng.permutation(_bins) * (_hi - _lo)

# one dict per case: baseline plus the sampled values
CASES = []
#for each sample index, create a dict of the baseline values, then update with the sampled values for each variable, and append to CASES
for _i in range(N_SAMPLES):
    #init w baseline values
    _params = dict(BASE_VALUES)
    #for the sampled variables, update the dict with the sampled value for this case
    for _name in BOUNDS:
        #for 
        _params[_name] = float(_columns[_name][_i])
    CASES.append(_params)

#change this for # of parallel instances
MAX_WORKERS = 2

# *************** post-processing (PyTecplot) *************** ***************
# Output names vary by HGS version/options.
HEAD_GLOB = f"{PREFIX}o.head_pm.*"
HEAD_VAR_HINT = "head"  # matched case-insensitively
IMG_WIDTH = 1600

# hgs2vtu: EDIT to however you run it by hand inside a case folder
HGS2VTU_CMD = ["hgs2vtu"] #convert to vtu, run in case folder
VTU_GLOB = "*.pm.*.vtu" # EDIT to match the files it writes

SALINITY_VAR_HINT = "conc_pm"     # matches conc_pm.tds only, not mass_sorbed_pm.tds
SALINITY_SCALE = 35.0             # relative 0-1 -> ppt, assuming full seawater = 35 ppt
PROFILE_X = [-20, 250]        # x locations (m) for the depth profiles

#for diff. maps
FIELD_DIR = RESULTS_DIR / "fields"     # per-case salinity fields saved by 02_postprocess

#this is just a helper function to generate case names and parameters
def case_name(i: int) -> str:
    return f"case_{i:03d}"

#case parameters for case i, meaning the baseline values plus the sampled values
def case_params(i: int) -> dict:
    """All template values for one case: baseline plus the sampled values"""
    return dict(CASES[i])