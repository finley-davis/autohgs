"""Generate all case folders and run grok + phgs on each (no Tecplot needed).

Usage:
    python 01_run_sweep.py  # run every case
    python 01_run_sweep.py --skip-done  # skip cases whose head output exists
"""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor

import config
import hgs_utils


def already_done(i: int) -> bool:
    #-------------------------------------------
    #-----Change from BASE_INIT (initial conditions) to BASE for transient runs
    #-------------------------------------------
    case = config.BASE / config.case_name(i)
    return any(case.glob(config.HEAD_GLOB))


def save_design():
    """Record which sampled values went with which case, for matching salinity results later."""
    config.RESULTS_DIR.mkdir(exist_ok = True)
    with open(config.RESULTS_DIR / "lhs_design.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case"] + list(config.BOUNDS))
        for i, p in enumerate(config.CASES):
            w.writerow([config.case_name(i)] + [f"{p[k]:.5f}" for k in config.BOUNDS])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-done", action = "store_true")
    args = ap.parse_args()

    save_design()
    jobs = [(i, config.case_params(i)) for i in range(len(config.CASES))
            if not (args.skip_done and already_done(i))]
    print(f"{len(jobs)} of {len(config.CASES)} cases to run")

    statuses = {}
    with ProcessPoolExecutor(max_workers = config.MAX_WORKERS) as ex:
        for i, params, status in ex.map(hgs_utils.run_case, jobs):
            statuses[config.case_name(i)] = status
            print(f"{config.case_name(i)}  marsh={params['z_marsh']:.4f}  "
                  f"trans={params['z_trans']:.4f}  {status}")

    hgs_utils.write_manifest(statuses)
    bad = [k for k, v in statuses.items() if v != "ok"]
    print(f"\nDone. {len(statuses) - len(bad)} ok, {len(bad)} not ok.")
    if bad:
        print("Check run.log in:", ", ".join(bad))


if __name__ == "__main__":
    main()