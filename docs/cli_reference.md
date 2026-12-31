# ZStar command-line reference

For joint BEC/phonon/IR/Raman sampling, see the
[Unified spectroscopy tutorial](unified_spectroscopy.md).

ZStar groups public commands by scientific object. Calculation workflows use
the same lifecycle wherever the operation exists:

```text
pre -> job (optional) -> run -> stat -> post
```

- `pre` creates inputs and writes `.zstar/<family>.json`.
- `run` executes the prepared stages serially and resumes completed stages.
- `job` writes one shell, Slurm, or Torque driver for the complete serial chain.
- `stat` reports prepared, running, completed, failed, and blocked stages.
- `post` validates and collects scientific outputs.

`prepare`, `status`, `collect`/`deal`, and `script` remain accepted compatibility
aliases. New documentation and automation should use the short canonical verbs.

## Public command tree

| Family | Canonical actions | Purpose |
| --- | --- | --- |
| `zstar bec` | `pre/job/run/stat/post` | Polarization, APT/BEC, and `BORN`; calculators: ABACUS + PYATB, VASP, CP2K, QE. |
| `zstar phonon` (`ph`) | `pre/job/run/stat/post/irrep/spectrum/inspect` | Displacements, serial force calculations, force constants, frequencies, Gamma irreps, finite-q bands and DOS, and a Gamma-mode stability audit. |
| `zstar spectra` | `pre/job/run/stat/post` | IR and Raman workflows for ABACUS + PYATB, VASP, CP2K, and QE. |
| `zstar piezo` | `pre/job/run/stat/post` | Proper bulk piezoelectric `e`, elastic `C`, and strain coefficients `d`; ABACUS + PYATB or native VASP. |
| `zstar dielectric` (`diel`) | `static` (`zero`), `freq`, `optics` | Ionic static response, frequency-dependent vibrational response, and electronic optics. |
| `zstar backend list` | `--check`, `--json`, `--discover` | List implemented capabilities and optionally check configured executables or plugins. |
| `zstar config` | `init/show/set/check` | Layered executable and launch configuration. |
| `zstar response` | `validate/import-bec/import-abacus/import-phonopy/intrinsic` | Calculator-neutral response documents and intrinsic low-dimensional response. |
| `zstar density` | `vasp-cube/qe-input/qe-sidecar/cp2k-block/sidecar` | Density-export adapters and provenance sidecars. |
| `zstar stru` | `convert/wyckoff` | Structure conversion and symmetry inspection. |
| `zstar data` | `db/qnep` | Traceable BEC/High-K databases and qNEP training-data export. |
| `zstar skill` | `install/path/preflight` | Install or inspect the packaged agent skill and run non-mutating preflight checks. |
| `zstar pot` | option-driven | Axis profiles, plane maps, directional profiles, vacuum steps, and mirror asymmetry. |

The old fine-grained commands (`gen`, `workflow`, `deal`, `postph`, `ir`,
`raman`, calculator-specific `*-bec`, and others) remain available as a
compatibility and expert layer. `zstar backend list` is the only public backend
entry.

## Calculator configuration

Initialize a project-local configuration and edit executable paths once:

```bash
zstar config init
zstar config set executables.abacus /opt/abacus/bin/abacus
zstar config set executables.pyatb /opt/pyatb/bin/pyatb
zstar config set executables.vasp /opt/vasp/bin/vasp_std
zstar config set executables.cp2k /opt/cp2k/bin/cp2k.psmp
zstar config check
```

The supported keys are `abacus`, `pyatb`, `vasp`, `cp2k`, `qe_pw`, `qe_ph`,
`qe_dynmat`, and `phonopy`. Resolution order, from lowest to highest priority,
is built-in defaults, user config, project config, and environment variables.
The project file is `.zstar/config.toml`; the user file is
`~/.config/zstar/config.toml` on Linux and `%APPDATA%/zstar/config.toml` on
Windows. `ZSTAR_CONFIG` selects an alternative user file. A one-run command-line
override has the highest priority.

Environment variables use names such as `ZSTAR_ABACUS_EXECUTABLE` and
`ZSTAR_QE_PW_EXECUTABLE`. Store the calculator executable in configuration;
ZStar adds `mpirun -np N` for shell/Torque jobs or `srun --ntasks=N` for Slurm.
Environment setup belongs in the selected job header.

### Cluster resources and environment

Queue, account, resources, time limits and module/source commands belong in a
single selected header: **Specified** `--header FILE`, then **Current**
`header.sh` in the workflow root, then **Global** `~/.zstar/header.sh`. There is
no merge or parent-directory search. If none exists, an editable default is
generated. MPI/OMP and executable paths remain configuration settings:

```bash
zstar config set execution.mpi 1
zstar config set execution.omp 40
zstar bec job --system slurm --header /path/to/header.sh
```

The same selection applies to `zstar phonon job`, `zstar spectra job`, and
`zstar piezo job`.
Selected contents are embedded in the script and hashed in
`.zstar/job_header.json`. Keep MPI/OMP consistent with the scheduler allocation.
Legacy resource flags and `--env-script` remain supported. For complete header
examples, default behavior, execution and restart, see [the tutorial](job_headers.md).

### ABACUS pseudopotentials and orbitals

`zstar bec pre` resolves ABACUS resources before creating displacement folders.
Use explicit directories for a case that differs from the user's defaults:

```bash
zstar bec pre --stru STRU \
  --pp /path/to/PSEUDO \
  --orb /path/to/ORBITAL
```

Otherwise configure the global defaults with:

```bash
zstar config set abacus.pseudo_dir /data/PSEUDO --user
zstar config set abacus.orbital_dir /data/ORBITAL --user
```

ZStar first tries the exact filename from `STRU`, then accepts a unique
element-prefix match such as `Si_*.upf` or `Si_*.orb`.  Ambiguous matches stop
with a candidate list and explain how to select an exact file or narrower
directory.  The input `STRU` is left unchanged; `.zstar/STRU.resolved` and
`.zstar/assets.json` provide the generated copy and resource provenance.

## Representative lifecycles

Run the following examples from a prepared workflow directory containing the
calculator inputs. ABACUS + PYATB bulk BEC:

```bash
zstar bec pre --stru STRU
zstar bec run
zstar bec stat --root .
zstar bec post --root .
```

These examples use local execution. On Slurm, replace the local `run` with
`zstar bec job --system slurm`, inspect the generated `run_zstar_born.slurm`,
then submit it with `sbatch run_zstar_born.slurm`. Wait for completion before
`post`; `job` alone does not execute any calculation.

Runs stream solver output and label each displacement, ABACUS/PYATB step and
check verdict. `zstar bec stat --json` also exposes saved steps and log paths.
See [workflow logs and failure diagnosis](workflow_diagnostics.md), including
Gamma-mode reports and missing dielectric-output diagnosis.

New calculations use a space-group tolerance of `1e-3 Å` for the Unified
Gamma workflow, standalone phonons, Wyckoff analysis and Born reconstruction.
The standalone Phonopy ABACUS interface uses Bohr, so ZStar passes the
equivalent value of about `0.001889726 Bohr`. Post-processing reuses the
preparation tolerance when available.
ZStar selects `phonopy-init` for displacement generation and force collection
on [Phonopy 4](https://phonopy.github.io/phonopy/migration-v4.html). Keep
`phonopy`, `phonopy-init` on 4.x and ZStar in the same environment.
Standalone Gamma eigenvectors use the input cell. NAC remains opt-in via `--nac`.

Review the plan printed by `bec pre` and `bec job` before submission.
For example, `Expected displacements: 4 | reference structures: 1 | total structures: 5`
means five structures in the Unified workflow. Standalone `phonon pre` and
`phonon job` count the displacements separately. The `spectra job` plan marks
the BEC ensemble when the spectra workflow reuses it. Counts include stages
already completed, which are skipped on resume. Use a clean directory when
preparing an existing case under a different policy.

`zstar bec pre` defaults to ABACUS + PYATB and
Phonopy's symmetry-adapted Unified BEC/Gamma displacement set, with
automatic +/- selection. The calculator and `--pyatb` switch remain optional;
specify `--calculator cp2k`, `vasp`, or `qe` only when changing backends.
`--ensemble cartesian` retains the legacy atom/direction layout used by the Separate BEC controls. See the
[Unified BEC/phonon tutorial](research/shared_response/USAGE.md) for scope,
actual displacement units, raw diagnostics, and compatibility.

The finite-displacement magnitude can be selected explicitly in Angstrom:

```bash
zstar bec pre --stru STRU --displacement 0.005
```

When omitted, the Unified workflow retains the historical default of `0.02 bohr`
(`0.0105835 Angstrom`). The requested value is passed to Phonopy, recorded in
`shared_response.json` and `.zstar/bec.json`, and checked against the actual
displacement vectors written to every `STRU`. This option is intended for
finite-difference convergence tests; production calculations should use a value
within the verified linear-response range of the chosen system and settings.

For a BEC-only convergence scan, `zstar bec run --no-electronic-dielectric`
skips the reference electronic dielectric calculation. `zstar bec post` then
writes the BEC and force-constant artifacts but intentionally omits `BORN`;
standard runs and all NAC calculations retain the electronic dielectric step.

For the Unified Gamma route, `zstar bec post` already generates the phonon
outputs. Prepare finite-q/supercell phonons in a separate directory. The
`--spectrum` option enables the complete Phonopy band/DOS route:

```bash
zstar phonon pre --spectrum --root . --stru STRU --input INPUT
zstar phonon run --root .
zstar phonon stat --root .
zstar phonon post --root . --stru STRU --physical-dim 3
cp path/to/BORN .
zstar phonon spectrum --root . --nac
```

Inspect a Gamma eigensystem before preparing spectra:

```bash
zstar phonon inspect --qpoints qpoints.yaml --json gamma_mode_audit.json
```

The audit reports each mode's mass-weighted overlap with rigid translation.
For `--dim 0`, it also recognizes molecular rotations. By default, a small
imaginary crystal translation is tolerated, while an imaginary internal or
translation/optical-mixed mode stops spectroscopy. Pure molecular rotations
are excluded from the internal spectrum; large rotational drift is marked
`CHECK` and warned about. The default `--imaginary-tolerance 20` is the
maximum tolerated crystal-translation drift, not a blanket optical-mode
allowance.
An overlap of at least 0.9 identifies a rigid mode; at most 0.1 identifies
an internal mode. Intermediate overlap is reported as mixed and requires
inspection. These classification thresholds do not establish whether a
non-rigid imaginary mode is a physical instability.

`--input` defaults to `INPUT` and accepts a user-provided ABACUS CPU or GPU
input file. ZStar stages it as `INPUT` in each displacement directory without
editing its calculator-specific settings; it must contain `cal_force 1`.
For 3D bulk jobs, MPI ranks with `OMP_NUM_THREADS=1` are generally preferred,
whereas low-dimensional and molecular jobs may use fewer MPI ranks and more
OpenMP threads. The scheduler header and execution configuration control the
actual allocation.

Without `--supercell`, ZStar repeats every periodic lattice vector until its
length is strictly greater than 10 Angstrom; `--supercell "2 2 2"` selects
explicit repeats. The path is generated from the standardized structure using
Seekpath with spglib symmetry data. A bulk case with `BORN` produces
`phonon_band_dos_wo_nac.pdf`, `phonon_band_dos_with_nac.pdf`, and
`phonon_band_dos_nac_comparison.pdf`, together with PNG previews and JSON
metadata. The comparison draws w/o NAC in blue and with NAC in red. Use
`--no-nac` to request only the uncorrected plot. NAC is restricted to bulk
systems with a compatible `BORN` file.

IR and Raman:

```bash
zstar bec pre --stru STRU
zstar spectra pre
zstar spectra run
zstar spectra stat
zstar spectra post
```

For scheduled execution, use `zstar spectra job --system slurm` or
`zstar phonon job --system slurm`, inspect the generated driver and submit it.
The spectroscopy example uses the Unified calculations;
`zstar spectra pre --method mode --stru STRU --qpoints qpoints.yaml` explicitly
selects the independent mode-displacement route.
For VASP slab spectra, `--dim 2 --modes-phonopy qpoints.yaml` supplies the
mode archive; only in-plane sheet response is reported. `zstar spectra post`
accepts `--incident-polarization EX EY EZ` together with
`--scattered-polarization EX EY EZ` for VASP Raman. For a z-periodic ABACUS
wire, zero-field PYATB Raman omits transverse self-consistent local-field
screening; `zstar raman screen-1d` collects separately computed x/y finite-field
probes while retaining the zero-field axial component. See the
[Sb2S3 example](../examples/IR_Raman_Spectra/Nanowire_Sb2S3/results/local_field_screened/README.md).

Proper bulk piezoelectric response:

```bash
zstar piezo pre --source run --root piezo --pp run --orb run
zstar piezo run --root piezo
zstar piezo stat --root piezo
zstar piezo post --root piezo
```

The ABACUS + PYATB route fits central finite-strain polarization, stress, and
internal-coordinate responses. For VASP, use `zstar piezo pre --calculator
vasp --input-dir input --root piezo`; the family selects VASP's native
piezoelectric and elastic responses for deriving `d`. The older
`zstar bec ... --piezo [--elastic]` switches remain available for compatibility.

Static and frequency-dependent dielectric response:

```bash
zstar dielectric static
zstar dielectric freq
```

Low-dimensional outputs use their documented source-field normalization.
For independently screened macroscopic slab data only, the optional
`--slab-boundary macroscopic` with `--thickness` converts the total tensor
using direct in-plane and inverse out-of-plane response. It does not add
missing local-field physics to PYATB results. See
[response conventions](response_conventions.md) and the
[ten-system benchmarks](../examples/Benchmarks/README.md).

## Electrostatic-potential coverage

`zstar pot` provides the complete analysis demonstrated by the validation cases:

```bash
zstar pot --cube ElecStaticPot.cube --axes z \
  --plane xy --plane-average --tile 5 5 \
  --direction a+b --mirror-test \
  --vacuum-sides --vacuum-window 0.75 --outdir potential
```

This command writes the one-dimensional potential, a tiled plane map with a
dashed central unit cell, a perpendicular-plane-averaged directional profile,
optimized one-period mirror analysis, and the two-surface vacuum potential
step. The mirror metric tests asymmetry within one selected periodic direction;
it does not compare `a+b` against `a-b`.

## Compatibility map

| Canonical command | Accepted legacy form |
| --- | --- |
| `zstar bec pre` | `zstar gen` |
| `zstar bec run/job/stat` | `zstar workflow run/status/script` |
| `zstar bec post` | `zstar deal` |
| `zstar phonon pre/post/irrep` | `zstar ph/postph/irrep` |
| `zstar spectra pre/job/run/stat/post` | `prepare/script/run/status/collect`; low-level `ir` and `raman` remain available |
| `zstar dielectric static/freq` | `zstar calc/freq` |
| `zstar stru convert/wyckoff` | `zstar vasp/wyckoff` |
| `zstar skill install/path/preflight` | `zstar agent-skill ...` |
