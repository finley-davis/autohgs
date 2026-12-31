"""PyTecplot post-processing: salinity figures, summaries and profiles per case and timestep.

Run it on the machine that has Tecplot; the HGS runs don't need it.

Usage:
    python 02_postprocess.py


NOTE: Currently, 01_run_sweep does not change vtu files
This needs to be changed, but for now, before 02_postprocess, run this in terminal base:

cd e:\Fin\HGS\Python\Scripts\autohgs

Get-ChildItem -Path .\sweep\case_* -Directory | ForEach-Object {
    Get-ChildItem -Path $_.FullName -Filter *.vtu -File |
        Remove-Item -Force
    Push-Location $_.FullName
    hgs2vtu
    Pop-Location
}
"""
import re

import numpy as np
import pandas as pd
import tecplot as tp # type: ignore
from tecplot.constant import PlotType # type: ignore
#axes were originally dependent upon eachother for some reason, but now they are independent
from tecplot.constant import AxisMode  # type: ignore 

import config
import hgs_utils


def _sort_key(p):
    """Sort by the number at the end of the name so ...0010 comes after ...0009."""
    m = re.findall(r"\d+", p.stem)
    return int(m[-1]) if m else -1


def load_vtu(path):
    """Load a .vtu into the active frame"""
    return tp.data.load_vtk(str(path))


def find_salinity_variable(dataset):
    """Return the dataset variable whose name contains config.SALINITY_VAR_HINT."""
    names = [v.name for v in dataset.variables()]
    for v in dataset.variables():
        if config.SALINITY_VAR_HINT.lower() in v.name.lower():
            return v
    raise KeyError(f"No variable containing '{config.SALINITY_VAR_HINT}'. Found: {names}")


def extract_profile(zone, var, x0):
    """Vertical profile at the mesh column nearest x0 on a 2D slice zone."""
    X = zone.values("X").as_numpy_array()
    Z = zone.values("Z").as_numpy_array()
    V = zone.values(var.name).as_numpy_array()
    cols = np.unique(np.round(X, 6))
    x_used = cols[np.argmin(np.abs(cols - x0))]      # snap to nearest node column
    m = np.isclose(X, x_used)
    order = np.argsort(Z[m])
    return x_used, Z[m][order], V[m][order] * config.SALINITY_SCALE


def process_case(case_dir, timestep):
    """Process one timestep for a case; return its summary and profile rows."""
    files = sorted(case_dir.glob(config.VTU_GLOB), key = _sort_key)
    if timestep >= len(files):
        return None, []
    last = files[timestep]

    tp.new_layout()  # fresh layout per case
    ds = load_vtu(last)
    var = find_salinity_variable(ds)
    vol = ds.zone(0)

    # slice through the middle of the one-element-thick slab -> a flat 2D zone
    sl = tp.data.extract.extract_slice(
                                       origin = (0, 0.5, 0),
                                       normal = (0, 1, 0),
                                       source = tp.constant.SliceSource.VolumeZones
                                       )

    frame = tp.active_frame()
    frame.plot_type = PlotType.Cartesian2D
    plot = frame.plot()
    plot.axes.x_axis.variable = ds.variable("X")
    plot.axes.y_axis.variable = ds.variable("Z")
    plot.fieldmap(vol).show = False # hide the 3D zone
    plot.fieldmap(sl).show = True # draw the slice
    plot.fieldmap(sl).contour.show = True
    plot.fieldmap(sl).mesh.show = False
    plot.contour(0).variable = var
    plot.contour(0).levels.reset_to_nice()
    plot.show_contour = True
    plot.show_mesh = False
    plot.view.fit()
    #make axes independent so that the y axis can be set to a fixed range for all cases
    plot.axes.axis_mode = AxisMode.Independent
    plot.axes.y_axis.min = -10
    plot.axes.y_axis.max = 1.5
    plot.axes.x_axis.min = -20
    plot.axes.x_axis.max = 250
    #reset contours
    plot.contour(0).levels.reset_to_nice(num_levels = 8)   
    #move the label
    legend = plot.contour(0).legend
    legend.show = True
    legend.vertical = False # horizontal bar, better for a wide strip
    legend.position = (90, 95)  # (x, y) as % of the frame; the anchor point of the legend


    config.FIG_DIR.mkdir(parents = True, exist_ok = True)
    tp.export.save_png(str(config.FIG_DIR / f"{case_dir.name}_salinity_final.png"),
                       width = config.IMG_WIDTH)

    #make directory to compare salinty differences between cases
    field_dir = config.FIELD_DIR / f"timestep_{timestep}"
    field_dir.mkdir(parents = True, exist_ok = True)
    fx = sl.values("X").as_numpy_array()
    fz = sl.values("Z").as_numpy_array()
    fs = sl.values(var.name).as_numpy_array() * config.SALINITY_SCALE
    land_surface = pd.DataFrame({"x": np.round(fx, 6), "z": fz})
    land_surface_elevation = land_surface.groupby("x")["z"].transform("max").to_numpy()
    solution_time = max(ds.solution_times)
    np.savetxt(field_dir / f"{case_dir.name}.csv",
               np.column_stack([
                   fx,
                   fz,
                   fs,
                   land_surface_elevation,
                   np.full(fx.shape, solution_time),
               ]),
               delimiter = ",",
               header = "x,z,salinity,land_surface_elevation,time_days",
               comments="")

    #summary stats over all zones at this timestep
    vals = np.concatenate([z.values(var.name).as_numpy_array() for z in ds.zones()])
    vals = vals * config.SALINITY_SCALE
    summary = {
        "case": case_dir.name,
        "timestep": timestep,
        "file": last.name,
        "var": var.name,
        "salinity_min": float(np.nanmin(vals)),
        "salinity_mean": float(np.nanmean(vals)),
        "salinity_max": float(np.nanmax(vals)),
    }

    # salinity vs depth at each requested x
    profile_rows = []
    for x0 in config.PROFILE_X:
        x_used, z, s = extract_profile(sl, var, x0)    # was: extract_profile(ds, var, x0)
        surface = z.max()
        for zi, si in zip(z, s):
            profile_rows.append({"case": case_dir.name, "timestep": timestep,
                                 "x": float(x_used),
                                 "z": float(zi), "depth": float(surface - zi),
                                 "salinity": float(si)})
    return summary, profile_rows


def main():
    rows, profiles = [], []
    for case_dir in sorted(config.BASE.glob("case_*")):
        processed = False
        try:
            for timestep in range(41):
                row, prof = process_case(case_dir, timestep)
                if row is None:
                    continue
                rows.append(row)
                profiles.extend(prof)
                processed = True
        except Exception as e:  # keep going if one case is odd
            print(f"{case_dir.name}: FAILED ({e})")
            continue
        if not processed:
            print(f"{case_dir.name}: no output files, skipped")
            continue
        print(f"{case_dir.name}: ok")

    config.RESULTS_DIR.mkdir(parents = True, exist_ok = True)
    manifest = pd.read_csv(config.BASE / "manifest.csv")
    pd.DataFrame(rows).merge(manifest, on = "case").to_csv(
        config.RESULTS_DIR / "case_summary.csv", index = False)
    pd.DataFrame(profiles).merge(manifest, on = "case").to_csv(
        config.RESULTS_DIR / "profiles.csv", index = False)
    print(f"\nWrote {len(rows)} case-timestep summaries to "
          "results/case_summary.csv and profiles.csv")


if __name__ == "__main__":
    main()