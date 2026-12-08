# nice_torax_torbeam_modern

Modern PDS coupled multi-physics MUSCLE3 workflow combining NICE inverse equilibrium reconstruction, TORAX core transport, and TORBEAM EC heating.

## Architecture

1. **NICE Inverse (`nice_inv`)**: Free-boundary equilibrium reconstruction from scenario magnetic boundaries and coil configurations.
2. **TORAX (`torax`)**: 1D core transport solver evolving kinetic profiles ($T_e, T_i, n_e$) and current density $j_\parallel$.
3. **HCD Workflow (`hcd_workflow` / `run_torbeam`)**: Electron Cyclotron Heating and Current Drive (ECRH/ECCD) coordinator.
4. **TORBEAM (`torbeam`)**: Paraxial beam tracing code modeling wave propagation and relativistic absorption.
5. **HCD2CORE_SOURCES (`hcd2core_sources`)**: Converts wave energy and momentum absorption into standard IMAS `core_sources` power and current drive profiles.
6. **OLC Validator (`validator`)**: Checks operational limits on coil currents (`iter-olc`).
7. **Sinks (`sink_nice`, `sink_torax`, `sink_hcd`, `sink_oi_hcd`)**: Record time-resolved output IDSs.

---

## Setup & Configuration for New Users

### 1. H&CD Actor Modules (`TORBEAM` and `HCD2CORE_SOURCES`)

By default, [workflows/lib/local_programs.ymmsl](../lib/local_programs.ymmsl) loads the PDS EasyBuild stack modules from `/work/projects/pds/stack/modules/all`:

- `TORBEAM/2026.11.02-intel-2025b-DD-4.1.1` (`$EBROOTTORBEAM/bin/torbeam_m3.exe` and `$EBROOTTORBEAM/lib`)
- `HCD2CORE_SOURCES/2026.10.27-intel-2025b-DD-4.1.1` (`$EBROOTHCD2CORE_SOURCES/bin/hcd2core_sources_m3.exe`)

If those modules are unavailable, the actor scripts fall back to local binaries and shared libraries under `workflows/nice_torax_torbeam_modern/bin/` and `workflows/nice_torax_torbeam_modern/lib/` (loading `IMAS-Fortran/5.6.0-intel-2025b-DD-4.1.1` and `INTERPOS/9.2.3-iimkl-2025b`).

### 2. Overriding `TORBEAM` or `HCD2CORE_SOURCES` Executables

To test a custom build of `torbeam_m3.exe` or `hcd2core_sources_m3.exe` without editing repository configuration files, set `$TORBEAM_EXE` and/or `$HCD2CORE_EXE` in `workflows/nice_torax_torbeam_modern/env.sh` (or in your environment before submitting):

```bash
export TORBEAM_EXE="/path/to/your/torbeam_m3.exe"
export HCD2CORE_EXE="/path/to/your/hcd2core_sources_m3.exe"
```

`bin/pds-run-case.sbatch` sources `env.sh` before starting MUSCLE3, and [workflows/lib/local_programs.ymmsl](../lib/local_programs.ymmsl) honours any non-empty `$TORBEAM_EXE` / `$HCD2CORE_EXE` override. If your custom `torbeam_m3.exe` dynamically links against a custom `libtorbeamIMAS.so`, place it in `workflows/nice_torax_torbeam_modern/lib/`.

---

## Running the Workflow

### 1. Materialize a Case
```bash
export SCENARIOS_REPO=/work/projects/pds/pds-scenarios   # default location
bin/pds-create-case nice_torax_torbeam_modern 105099    # -> cases/nice_torax_torbeam_modern_105099
```

`pds-create-case` stacks:
- `workflow.ymmsl` (component definitions, coupling topology)
- `settings.ymmsl` (generic case parameters, resource allocations)
- `cases/overrides/nice_torax_torbeam_modern_<shot>.ymmsl` (shot-specific overrides)

All configuration files (`config_nice.xml`, `config_torax.py`, `input_torbeam.xml`, `input_hcd2core_sources.xml`, `ec_waveforms.yaml`) are localized and frozen into `cases/<case_name>/config/`.

### 2. Submit to Slurm
Submit the materialized case to the cluster queue. For multi-slice coupled simulations (such as `105073`, `105106`, or full shots with >60 equilibrium slices and coupled ray tracing), always increase the allowed batch walltime to **3 hours** and select the standard production partitions (`sun,vega,sirius`) to avoid hitting the 1-hour debug partition limit:

```bash
sbatch --time=03:00:00 -p sun,vega,sirius bin/pds-run-case.sbatch cases/nice_torax_torbeam_modern_105073
```

> [!TIP]
> The default `#SBATCH --time=00:59:00` in `bin/pds-run-case.sbatch` routes jobs to debug partitions (`sun_debug`, `vega_debug`, `sirius_debug`) which enforce a strict 1-hour limit. Overriding `--time=03:00:00` routes to standard queues and provides ample headroom for inverse equilibrium reconstruction and coupled transport iterations.

### 3. Verify Output Against Baseline
Once the simulation completes, compare the generated profiles and equilibrium against baseline results:

```bash
module load PDS
python3 workflows/nice_torax_torbeam/compare_to_baseline.py cases/runs/nice_torax_torbeam_modern_105099_<timestamp>
```

