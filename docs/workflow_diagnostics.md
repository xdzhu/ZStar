# Workflow Logs and Failure Diagnosis

ABACUS + PYATB BEC and Raman runs print flushed progress messages and stream
external stdout and stderr to the terminal. Generated Shell, Slurm and PBS
drivers retain this output in the scheduler log and `.zstar/workflow.log`.
Regenerate an existing job script with `zstar bec job --system slurm` after
upgrading to obtain the unbuffered environment and failure-location hint.

```text
[time] [disp-002] [stage-start] [START] index=3; total=7; path=...
[time] [disp-002] [ABACUS SCF] [START] cwd=...; log=...; command=...
... ABACUS stdout and stderr ...
[time] [disp-002] [ABACUS SCF] [PASS] exit=0; elapsed=42.1s; log=...
[time] [disp-002] [INSULATION] [PASS] SCF-mesh gap=1.234000 eV; ...
[time] [disp-002] [PYATB polarization/dielectric] [START] ...
```

## Locate the Last Step

```bash
zstar bec stat
zstar bec stat --json
tail -n 80 .zstar/workflow.log
```

The status table includes `last_step`. Failed and last-recorded running stages
show their update time and exact log path. The JSON form supports batch
inspection without parsing a formatted table. A `running` record describes the
last saved state; check Slurm/PBS if a process was killed or reached its wall
time, since an externally killed process cannot always write a final failure.
Completed stages whose required files are missing are shown as `stale`; this
read-only status check does not rewrite the saved state. A rough remaining
serial wall-time estimate is shown only after at least two completed
displacement timings are available; it excludes scheduler queue time.

For a Slurm allocation, optionally query actual allocated CPUs and elapsed
time via `sacct`:

```bash
zstar bec stat --job-id 123456 --budget-core-hours 100
zstar bec stat --job-id 123456 --budget-core-hours 100 --json
```

The core-hour figure is allocated CPUs multiplied by elapsed wall time for
**one job**, not CPU utilization, site billing or a total over a multi-job
campaign. The budget comparison is an advisory monitor: it does not cancel the
job or enforce a hard limit. Set scheduler walltime and resource limits
separately. If `sacct` is unavailable or has not recorded the allocation,
ZStar reports that condition instead of inventing usage.

| File | Contents |
| --- | --- |
| `.zstar/logs/<stage>.log` | Commands, working directories, streamed solver output, exit codes and elapsed times |
| `.zstar/progress.log` | Compact workflow events, failures and resume hints |
| `.zstar/workflow.jsonl` | Structured workflow events |
| `.zstar/stages/*.json` | Saved component state, active step, error and log path |
| `.zstar/symmetry.json` | Actual symmetry tolerance, rotation orthogonality and atom-mapping checks |
| `<stage>/zstar_insulation.json` | Reference or displaced-structure insulating-state verdict |
| `.zstar/gamma_modes.json` | Gamma eigenvector classifications and harmonic-response eligibility |
| `.zstar/force_constants_diagnostics.json` | Raw and projected Hessian residuals and rigid/internal coupling |
| `.zstar/molecular_apt_diagnostic.json` | Unprojected molecular APT and charge-sum diagnostics |
| `.zstar/molecular_apt_validation.json` | Experimental molecular APT source and output fingerprints |

Repeat `zstar bec run` after correcting the cause. Completed outputs are
checked and reused; `SKIP` identifies these stages. For Unified Raman static
responses, each private `static/<stage>/run.log` contains PYATB output and a
`failed.json` records a caught error. An explicit redirection inside a custom
solver command, such as `abacus > other.log`, still sends that solver's output
to the chosen file rather than stdout.

## Interpret the Checks

**Insulating state.** The reference reports both the PYATB path/MP diagnostic
and the ABACUS SCF-mesh gap, the threshold, fractional occupations and occupied
band count. Each displacement checks its SCF mesh and consistency with the
reference occupied manifold. `PASS`, `FAIL`, `SKIP` and `DRY-RUN` are distinct;
a dry run does not certify an insulating state.
For an isolated molecule, the reference check instead verifies the explicit
Gamma SCF occupations and gap; a crystalline band path is not applicable.

**Symmetry.** Space-group recognition defaults to 0.001 Å. Unified response
uses the shared invariant metric of the detected group for Cartesian tensor
rotations. The reference cell, atomic coordinates and fractional operations
remain unchanged. Check the raw and corrected rotation errors and site
mapping residual in `.zstar/symmetry.json`. If mapping fails, check units,
species, boundary conditions and the reference structure. Review the
displacement and reference counts printed before execution. A real
distortion below the recognition tolerance may be unresolved. New shared jobs
record a fingerprint of the integer rotations and site permutations. Execution
and collection check the same group action independently of the operation
order. For polar or soft-mode systems, compare the raw responses with the
results after enforcing the acoustic sum rule.

**ABACUS versions.** ZStar requests text matrices with `out_mat_hs2 1` and
`out_mat_r 1`. Develop accepts the first as an alias for `out_hsr 1`.
ZStar consolidates conflicting switches and retains optional precision fields.
All three tested builds accept those inputs. In 3.10.1 LTS these parameters
only switch the outputs on or off. The second integer sets the text precision
in 3.11.0-beta16. ABACUS internal symmetry settings
remain independent from ZStar's space-group tolerance.

| Data | 3.10 LTS | 3.11 develop |
|---|---|---|
| Input echo | `INPUT` | `INPUT.info` |
| Occupations | `istate.info` | `eig_occ.txt` |
| Nonmagnetic charge | `SPIN1_CHG.cube` | `chg.cube` |
| Electrostatic potential | `ElecStaticPot.cube` | `potes.cube` or `pot_es.cube` |
| Relaxed structure | `STRU_ION_D` | `STRU_FINAL` |
| Hamiltonian and overlap | `data-HR-sparse_SPIN0.csr`, `data-SR-sparse_SPIN0.csr` | `hrs1_nao.csr`, `sr_nao.csr` |
| Position | `data-rR-sparse.csr` | `rrx_nao.csr`, `rry_nao.csr`, `rrz_nao.csr` |

For nonmagnetic LCAO text CSR, ZStar creates a private PYATB view under each
stage's `.zstar/` and preserves the native `OUT.*` files. Develop omits zero
blocks independently for each matrix. Conversion aligns the union of lattice
vectors and stops on missing files, truncated records or conflicting position
components. Check the `INPUT` suffix if several `OUT.*` directories exist.
Keep charge, occupation and matrix outputs from different versions separate. Spin-polarized, binary, NPZ and appended multi-frame matrices are
outside this validation.

SiC passed on 3.10.0 LTS, 3.10.1 LTS and 3.11.0-beta16 on the Hefei cluster.
The CPU code in 3.10.1 uses `fftw_plan_guru_dft` with two batch dimensions.
The Intel MKL 2021.3 interface returned a null plan in this environment.
If an abnormal initial charge precedes `Can't find even an electron!` at the
first SCF step, check the FFT interface and the initial electron count.
Linking native double-precision FFTW3 and its threading library before MKL
resolved this case. See the [regression record](development/symmetry_abacus_validation.md).

**Gamma stability.** `zstar bec post` saves the eigenvector audit alongside
the BEC and force constants. The classification uses mass-weighted overlap
with rigid translation (and rigid rotation for molecules), not the sign or
index of a frequency alone. The default 20 cm^-1 imaginary tolerance applies
to translational drift; it does not hide a small imaginary optical mode.
The heuristic rigid-overlap threshold is 0.99; mode projections within a
degenerate subspace depend on the chosen basis. For 1D systems the axial
rotation is reported as a candidate and is not an automatic exemption for a
negative mode. Mixed or non-translational negative modes and large negative
translation drift require inspection. The raw Hessian report also shows
reciprocity, translation residuals and rigid/internal coupling. A positive
internal block alone does not establish stability of the complete Hessian or
the phonons away from Gamma.

To examine existing results without submitting calculations:

```bash
zstar phonon inspect --dim 1 --qpoints qpoints.yaml \
  --force-constants FORCE_CONSTANTS.raw \
  --projected-force-constants FORCE_CONSTANTS --json gamma_review.json
zstar phonon compare --dim 1 --reference abacus/qpoints.yaml \
  --candidate vasp/qpoints.yaml --json mode_comparison.json
zstar phonon translation-check --calculator abacus --dim 1 \
  --reference reference_scf --translated translated_scf --json translation_check.json
```

`compare` requires the same cell, atom order, masses and geometry (apart from
a global translation), and matches nearly degenerate subspaces by their
eigenvector overlaps. Adjust the geometry and degeneracy tolerances only when
their meaning is justified. `translation-check` reads two existing completed
static ABACUS or VASP calculations; it does not generate or run either one.
It reports the printed-force difference and available input fingerprints, but
cannot infer whether a calculator already removed force drift. Neither tool
certifies an entire band structure or proves agreement of IR/Raman intensities.

**Molecular APT.** The experimental ABACUS Unified 0D path uses Gamma-point
closed-shell position matrices and checks the unprojected APT sum before
projection. It records source hashes and the size of the correction. A passed
sum-rule check is necessary, not independent evidence of accuracy or vacuum
convergence. Old 0D Berry-based `BEC.dat` files without a matching validation
record cannot be silently reused for Unified IR; retain the original SCFs and
recollect when compatible source matrices are available. Spin-polarized,
charged and non-Gamma cases are not supported by this position-matrix route.

## BEC Exists but the Dielectric Directory Does Not

`bec run` and `bec post` do not themselves calculate the total harmonic
dielectric response. After successful BEC collection, run:

```bash
zstar dielectric static
# or:
zstar dielectric freq
```

The electronic background in `BORN` is not the total static dielectric tensor.
If a dielectric command fails, its state is retained as
`.zstar/stages/dielectric-static.json` or `dielectric-freq.json`, even if no
output directory was created. `zstar bec stat` includes these attempted steps
when they were run in the same workspace. Inspect the reported error and the
Gamma audit:

```bash
zstar phonon inspect --qpoints qpoints.yaml --json gamma_review.json
```

A `BLOCKED` Gamma verdict explains why a stable harmonic dielectric response
was refused while the BEC data remain available. `--allow-imaginary` is an
explicit override for analysis of selected stable modes, not a remedy for an
unstable equilibrium structure or a validated equilibrium static permittivity.
