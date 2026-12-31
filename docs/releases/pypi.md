# ZStar

<p align="center"><img src="https://raw.githubusercontent.com/xdzhu/ZStar/main/docs/logo.png" alt="ZStar logo" width="176"></p>

[![PyPI](https://img.shields.io/pypi/v/zstar)](https://pypi.org/project/zstar/)
[![Python](https://img.shields.io/pypi/pyversions/zstar)](https://pypi.org/project/zstar/)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](https://www.gnu.org/licenses/gpl-3.0.html)

ZStar is a unified toolkit for polarization, Born effective charges, dielectric
and piezoelectric responses, and infrared and Raman spectra. Its principal
workflow uses ABACUS, PYATB, and Phonopy.

## What's new in 0.4.1

ZStar now shows the expected number of displacements and reference structures
before submission. Phonopy and spglib use a common default distance tolerance
of **0.001 Å**. For slightly rounded cells, ZStar orthogonalizes the Cartesian
rotations while preserving the input lattice and atomic coordinates.

The nonmagnetic LCAO workflow reads text CSR matrices from **ABACUS 3.10.0
LTS, 3.10.1 LTS and develop 3.11.0-beta16**. It checks the matrix contents
before reusing converted files. See the [validation results and tested builds](https://github.com/xdzhu/ZStar/blob/v0.4.1/docs/development/symmetry_abacus_validation.md)
for the SiC comparison and the limits of this coverage.

## Quick Start

Install ZStar and download the public examples:

```bash
pip install -U zstar
git clone https://github.com/xdzhu/ZStar.git
```

The `pip install` command alone is sufficient when the reproducible examples
are not needed; examples are distributed through GitHub rather than the wheel.

Follow the [calculator configuration guide](https://github.com/xdzhu/ZStar/blob/main/docs/cli_reference.md#calculator-configuration)
to set ABACUS, PYATB, and MPI/OMP, then confirm the two executables with
`zstar config check`.

The supplied two-atom 3C-SiC case is the shortest complete route to BEC,
Gamma-point phonons, IR, and Raman results:

```bash
cd ZStar/examples/3D_Bulk/SiC
cp -r run work
cd work

zstar bec pre --stru STRU
zstar bec run --dry-run
zstar bec run
zstar bec stat
zstar bec post

zstar spectra pre --root spectra --response .
zstar spectra run --root spectra
zstar spectra stat --root spectra
zstar spectra post --root spectra
```

The BEC stages construct BEC and Gamma force constants from the common
displacements. The spectroscopy stages obtain IR from the BEC and modes and
run the additional PYATB responses required for Raman. Repeated runs resume
completed stages. Expect opposite Si/C BEC values near 2.70 e and a triply
degenerate optical mode near 773 cm^-1; matching spectra are archived in the
GitHub case.

Copy this example request into a compatible coding agent.

```text
Install the zstar-workflows skill from https://github.com/xdzhu/ZStar.
The skill is in zstar/agent_skills/zstar-workflows on the main branch.
Install ZStar from the same repository if the CLI is missing.
Then use $zstar-workflows to reproduce the 3C-SiC Quick Start in
examples/3D_Bulk/SiC. Copy the run/ inputs to a fresh working directory.
Run preflight, then run the BEC, Gamma-point phonon, and IR/Raman workflow
if ABACUS and PYATB are available. Report the BEC tensors, optical-mode
frequencies, and IR and Raman output paths.
```

## Highlights

- Unified symmetry-adapted BEC/APT, Gamma force constants and static nonresonant
  Raman derivatives from the same calculations. Retained electronic matrices
  supply additional PYATB responses without additional SCFs.
- Molecular atomic polar tensors (APT) from ABACUS + PYATB or CP2K dipoles.
- Symmetry reduction, full-cell reconstruction, and acoustic-sum-rule correction.
- Serial and resumable `0.no-move -> displacements` execution.
- Reuse of the converged reference charge density.
- A combined insulating-state gate using a PYATB path diagnostic and the
  complete ABACUS SCF k mesh, followed by displaced-state manifold checks.
- Live ABACUS/PYATB output, stage and failure-location records, symmetry
  diagnostics, and eigenvector-aware Gamma stability reports. See the
  [diagnostic guide](https://github.com/xdzhu/ZStar/blob/main/docs/workflow_diagnostics.md).
- Shell, Slurm, and Torque/PBS drivers with Specified, Current, or Global headers.
- Legacy and direct-static-response PYATB compatibility.
- Hybrid 1D BECs: transverse charge-density dipoles plus longitudinal Berry polarization.
- Hybrid 2D BECs: Berry-phase in-plane response plus cube-integrated out-of-plane dipole.
- IR, Raman, and static/frequency-dependent dielectric response.
- Proper bulk piezoelectric and elastic response through the ABACUS + PYATB
  finite-strain API or VASP-native collection.
- [PYATB input preparation](https://github.com/xdzhu/ZStar/blob/main/docs/predicted_hamiltonians.md)
  for Hamiltonians predicted by DeepH, HamGNN, NextHAM, and Hot-Ham.
- A packaged `zstar-workflows` agent skill with JSON preflight.
- Slab electrostatic-potential maps, directional profiles, and local two-sided
  vacuum diagnostics.

## Examples

![IR and Raman spectra for bulk, slab, wire, and molecular examples](https://raw.githubusercontent.com/xdzhu/ZStar/main/docs/paper_figures/manuscript_spectroscopy.png)

The four rows compare ABACUS and VASP spectra with literature frequencies or
curves. The VASP IR spectrum for Sb2S3 uses finite-displacement Born charges.
Full inputs, results, and bilingual tutorials are in the
[GitHub example library](https://github.com/xdzhu/ZStar/tree/main/examples).

Representative archived results include `Z*(Ti) = 7.440 e` for cubic BaTiO3,
`Z*(B,parallel) = 2.702 e` for monolayer hBN,
`(Zrr,Ztt,Zzz)_B = (0.397,1.256,2.745) e` for BN(9,0), and
`q_GAPT(O) = -0.481 e` for H2O. Periodic values are BEC components; the molecular
value is the APT invariant `Tr(A)/3`.

The [piezoelectric examples](https://github.com/xdzhu/ZStar/tree/main/examples/Piezoelectric_Response)
retain complete PBE `e`, `C`, and `d` tensors for wurtzite AlN and ZnO from
both ABACUS + PYATB and native VASP routes, together with self-checking inputs
and literature anchors.

## Installation

Install or upgrade the latest stable release:

```bash
pip install -U zstar
zstar --version
```

Python 3.10 or newer is required. Phonopy is installed as a Python dependency;
ABACUS and PYATB must be available for workflows that use them. The core
installation uses `spglib` for symmetry and does not require `pymatgen`.

For VASP `vasprun.xml`, `CHGCAR/POTCAR`, or legacy smodes/Wyckoff adapters, install the optional extra:

```bash
pip install -U "zstar[vasp]"
```

Configure external executables in `.zstar/config.toml` and verify them:

```bash
zstar config init
zstar config set executables.abacus /opt/abacus/bin/abacus
zstar config set execution.mpi 1
zstar config set execution.omp 20
zstar config check
zstar backend list --check
```

For ABACUS cases whose pseudopotentials and numerical orbitals are stored in
shared libraries, provide their directories during preparation:

```bash
zstar bec pre --stru STRU \
  --pp /path/to/PSEUDO \
  --orb /path/to/ORBITAL
```

Frequently used directories can be configured globally with
`abacus.pseudo_dir` and `abacus.orbital_dir`.
ZStar preserves the source `STRU`, writes a resolved copy to
`.zstar/STRU.resolved`, records selected files and checksums in
`.zstar/assets.json`, and stops with an actionable error when matching files
are missing or ambiguous.

## Agent skill

Install the bundled agent skill and open a new agent session:

```bash
zstar skill install
zstar skill preflight --root . --lane bec --dim bulk
```

Invoke it explicitly as `$zstar-workflows`. The skill preserves ZStar's
dimensional conventions, resumable state, permission boundaries, and
artifact-based completion checks. Use `zstar skill install --force` after
upgrading the package.

## Serial BEC Workflow

```bash
# Generate 0.no-move and displacement folders
zstar bec pre --stru STRU

# Run one resumable serial chain
zstar bec run

# Inspect progress
zstar bec stat --root .

# Construct symmetry-consistent BEC tensors
zstar bec post --root .
```

For a `z`-periodic 1D wire, use `--dim 1` throughout. ZStar obtains the two
transverse polarization columns from high-precision charge-density cubes and
the longitudinal column from PYATB Berry polarization:

```bash
zstar bec pre --stru STRU --dim 1
zstar bec run --root .
zstar bec post --root .
```

The source snapshot includes complete BN(9,0) nanotube and Sb2S3-chain examples
with clean `run/` inputs, `results/` archives and resumable `run.sh` scripts.
Their BECs and Gamma force constants come from the same symmetry-adapted SCFs.
Additional normal-mode polarizability derivatives provide Raman spectra.
The Sb2S3 comparison retains original public reference curves and the observed
Raman-intensity differences; its reference is a computational dataset, not a
verified associated journal article. See the
[one-dimensional guide](https://github.com/xdzhu/ZStar/blob/main/docs/one_dimensional_workflow.md).

For an isolated molecule, `--dim 0` generates and collects atomic polar
tensors in units of `e`. The name is deliberate: an APT is the molecular
analogue of a periodic-crystal BEC.

```bash
zstar bec pre --stru STRU --dim 0
zstar bec run --root .
zstar bec post --root .
```

For a 2D slab, use `--dim 2` in generation, execution, and post-processing.
Full `x/y/z` displacements are required because the out-of-plane polarization
column is obtained from the real-space slab dipole. The slab normal must
currently align with Cartesian `z`.

Run a complete two-dimensional response calculation through the canonical BEC
lifecycle:

```bash
zstar bec pre --stru STRU --dim 2
zstar bec run
zstar bec post
```

The low-level `zstar polar2d` command is retained only for auditing an existing
reference/displaced cube pair.

The default insulating gate starts from `0.no-move` and uses:

```bash
pyatb_input --band
```

ZStar combines this path diagnostic with the occupations and minimum gap on the
complete ABACUS SCF k mesh. Both checks must pass, and every displaced SCF must
remain insulating with the same occupied-band count as the reference. Use
`--gap-mode mp` to replace the path diagnostic with an additional PYATB
Monkhorst-Pack diagnostic; the ABACUS mesh check remains active.

Generate one environment-specific driver:

```bash
zstar bec job --system shell
zstar bec job --system slurm --queue compute --tasks 28
zstar bec job --system torque --queue batch --tasks 28
```

Shell/Torque default to `mpirun -np N`; Slurm defaults to
`srun --ntasks=N`. Use `--dry-run` for an environment and state-output smoke
test without launching an electronic-structure calculation.

## Phonon, IR, and Dielectric Response

```bash
# INPUT must contain: cal_force 1
zstar phonon pre --stru STRU --dim "2 2 2"
zstar phonon run --root .
zstar phonon stat --root .
zstar phonon post --root .
zstar phonon irrep --root . --file irreps.yaml --mode db

# Copy BORN and Z-BORN-symm.out from the BEC workflow.
zstar dielectric static --qpoints qpoints.yaml --born Z-BORN-symm.out --dielectric BORN
zstar dielectric freq --qpoints qpoints.yaml --born Z-BORN-symm.out --dielectric BORN
zstar spectra pre --calculator abacus --kind ir --root ir_spectrum \
  --qpoints qpoints.yaml --born Z-BORN-symm.out --dielectric BORN
zstar spectra post --root ir_spectrum
```

`zstar dielectric freq` writes the zero-frequency tensor, real and imaginary response
tables, and PNG/PDF/SVG plots by default. Use `--no-plot` for data-only
post-processing.

For `--dim 1`, dielectric/IR response is reported as an `Angstrom^2` line
polarizability; for `--dim 2`, it is a sheet polarizability unless an effective
`--thickness` is supplied. Gamma-point 1D IR/Raman is supported, while finite-q
polar phonons still require a genuine 1D Coulomb cutoff and must not use bulk NAC.

## Raman Workflow

The ABACUS + PYATB Unified route now uses the same displacement SCFs for
BEC/APT, Gamma phonons, IR and static nonresonant Raman. In a prepared BEC
directory, use `zstar spectra pre`, `zstar spectra run`, and `zstar spectra post`.
Raman adds dielectric postprocessing of retained matrices, not additional SCFs.
`--response PATH` selects another completed ensemble; `--method mode` keeps
explicit normal-mode finite differences for comparison. Other calculators
retain their documented native response workflows.

For bulk piezoelectric response, use the dedicated command family:

```bash
zstar piezo pre --calculator vasp --input-dir input --root response
zstar piezo run --root response
zstar piezo post --root response
```

This requests VASP's native piezoelectric and elastic response and derives `d`.
The lower-level `zstar bec ... --piezo [--elastic]` switches remain available
for compatibility. For native electric and Gamma-phonon response, use
`zstar bec pre --calculator vasp --input-dir input --root response --phonons`.
A completed response can be reused by `zstar spectra pre
--calculator vasp --response response --root spectra`. IR needs no additional
VASP calculation; Raman still needs mode-displaced dielectric derivatives.
See the [native response guide](https://github.com/xdzhu/ZStar/blob/main/docs/vasp_native_response.md)
for units, quality checks and the tested SiC/AlN cases.

```bash
zstar spectra pre --calculator abacus --kind raman --root raman \
  --stru STRU --qpoints qpoints.yaml \
  --modes "4-12" --copy INPUT-scf --copy KPT

zstar spectra run --root raman --reference 0.no-move
zstar spectra post --root raman
```

The Raman runner reuses the reference insulating gate and charge density, records every `plus`/`minus` stage, collects central-difference dielectric derivatives, and writes a Placzek spectrum.

### Isolated molecules (`--dim 0`)

The same mode-pair workflow can calculate normalized molecular IR and Raman
spectra in one resumable run:

```bash
zstar spectra pre --calculator abacus --kind all --root raman --dim 0 \
  --stru STRU --qpoints qpoints.yaml --modes "4-12" \
  --copy INPUT-scf --copy KPT
zstar spectra run --root raman --reference 0.no-move \
  --spectrum-outdir raman_spectrum --ir-outdir ir_spectrum
zstar spectra post --root raman
```

ZStar converts Berry polarization through `dmu/dQ = V*dP/dQ` and the
dilute-supercell dielectric response through
`dalpha/dQ = V/(4*pi)*d(epsilon_r)/dQ`. Existing prepared mode-pair results can
be checked with `zstar spectra stat` and reprocessed with `zstar spectra post`.

## Electrostatic Potential Diagnostics

```bash
zstar pot --cube OUT.ABACUS/ElecStaticPot.cube \
  --axes z --plane xy --plane-average \
  --direction a+b --mirror-test \
  --vacuum-sides --vacuum-exclude 6.0 --vacuum-window 0.75 \
  --polar-arrow auto --outdir potential
```

For a dipole-corrected polar slab, the two vacuum levels are averaged in local
windows next to the surface exclusion boundaries. This avoids contaminating a
surface plateau with the potential-reset segment. Directional profiles such as
`--direction a+b` and `--direction a-b` are inspection diagnostics rather than
polarization magnitudes.

## Main Outputs

| File | Meaning |
| --- | --- |
| `BEC.rep.raw.dat` | Raw explicitly calculated representative tensors. |
| `BEC.raw.dat` / `BEC.dat` | Full-cell raw / symmetry-reconstructed and neutral BEC tensors. |
| `BORN` | Electronic dielectric tensor plus Phonopy-order BECs. |
| `response.json` | Calculator-neutral responses, dimensionality, field conventions and provenance. |
| `response_fit.json` | Unified raw/projected BECs and joint reconstruction diagnostics. |
| `FORCE_CONSTANTS` / `qpoints.yaml` | Gamma force constants and the zone-center eigensystem. |
| `ir_spectrum/` | Mode charges, IR spectrum, static tensor, and complex line/sheet/bulk response. |
| `static_response.json` | Zero-frequency tensor with dimensional convention and electronic-background provenance. |
| `dielectric_response.pdf` / `.svg` | Editable real/imaginary frequency-response plots. |
| `raman_spectrum/` | Raman activities, tensors, and broadened spectrum. |

## Citation

If you use ZStar, please cite the software article:

```bibtex
@misc{Zhu2026ZStar,
  title        = {ZStar: A unified toolkit for polarization, Born effective charges, dielectric and piezoelectric responses, and infrared and Raman spectra},
  author       = {Zhu, Xudong and Li, Junhong and Jin, Gan and Guan, Zheng and Zhang, Meng and He, Lixin},
  year         = {2026},
  eprint       = {2609.16802},
  archivePrefix = {arXiv},
  primaryClass = {cond-mat.mtrl-sci},
  url          = {https://arxiv.org/abs/2609.16802}
}
```

Machine-readable citation metadata are maintained in the
[CITATION.cff](https://github.com/xdzhu/ZStar/blob/main/CITATION.cff) file.

## License

ZStar is distributed under GPL-3.0.
