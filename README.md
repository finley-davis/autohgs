NOTE: This is not organized yet


# AutoHGS Transient Sweep

AutoHGS runs a transient HydroGeoSphere (HGS) simulation for each parameter set using its corresponding steady-state restart files.

## Folder Structure and Files

| Folder / File | Description |
|---|---|
| `template.grok` | Source input file used to generate every transient case. |
| `config.py` | Contains folder paths, parameter sample values, HGS commands, and output settings. |
| `sweep_0/case_###/` | Stores the initial condition files for each case. Files other than `.asv` files are generally not required. |
| `sweep/case_###/` | Stores the transient model files and simulation outputs for each case. |
| `results/` | Stores the sample design, summary statistics, and salinity fields. |
| `figures/` | Stores generated salinity plots. |

### Initial Conditions

Each transient case reads the following restart files from its corresponding `sweep_0/case_###/` directory:

- `templateo.head.asv`
- `templateo.conc.asv`

**Important:** Both restart files must exist before starting the sweep. The code must be configured to locate and use these files.

> **Note:** Initial condition handling is currently not fully accessible to other users. I plan to simplify this process in a future update.

## 1. Run the Transient Sweep

Open PowerShell in the project directory and run:

```powershell
python3 01_run_sweep.py
```

The script:

1. Creates case directories from `sweep/case_000/` through `sweep/case_019/`.
2. Generates a Grok input file for each parameter set.
3. Runs Grok and PHGS for each case.
4. Runs `hgs2vtu` when matching VTU files do not already exist.

HGS executables must be available on your system PATH:

- `grok.exe`
- `phgs.exe`

### Skip Completed Cases

To skip cases that already have head output files in the `sweep` directory, run:

```powershell
python 01_run_sweep.py --skip-done
```

### Sweep Outputs

The sweep generates the following files:

| Output | Description |
|---|---|
| `results/lhs_design.csv` | Parameter sample design. |
| `sweep/manifest.csv` | Run manifest containing information about the simulation cases. |

## 2. Convert Results and Postprocess

The `01_run_sweep.py` script automatically runs `hgs2vtu` when matching VTU files do not already exist.

**Important:** If a case contains VTU files from an earlier simulation, remove and regenerate them before postprocessing. Otherwise, plots may use outdated transient results.

Run the following PowerShell commands from the project directory:

```powershell
Get-ChildItem -Path .\sweep\case_* -Directory | ForEach-Object {
    Get-ChildItem -Path $_.FullName -Filter *.vtu -File | Remove-Item -Force
    Push-Location $_.FullName
    hgs2vtu
    Pop-Location
}
```

### Run the Postprocessor

On a machine with Tecplot and PyTecplot installed, run:

```powershell
python 02_postprocess.py
```

The postprocessor sorts VTU files by their numeric suffix and processes timesteps **0 through 40**.

### Postprocessing Outputs

| Output | Description |
|---|---|
| `figures/` | Generated salinity plots. |
| `results/fields/timestep_<index>/<case>.csv` | Extracted salinity field data for each case and timestep. |
| `results/case_summary.csv` | Summary statistics for each simulation case. |
| `results/profiles.csv` | Extracted depth profiles. |

## 3. Generate the Salinity Difference Map

Run:

```powershell
python 03_difference_map.py
```

The script compares the cases with the lowest and highest `z_marsh` values using the extracted fields in:

```text
results/fields/timestep_40/
```

It also calculates and plots the standard deviation of salinity across all simulation cases.

The resulting figure is saved to:

```text
results/salinity_difference_map.png
```

## Requirements

- Python 3
- HydroGeoSphere (HGS)
- Grok (`grok.exe`)
- PHGS (`phgs.exe`)
- Tecplot
- PyTecplot

