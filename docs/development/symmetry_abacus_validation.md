# Symmetry and ABACUS validation for ZStar 0.4.1

## How to check a displacement plan

New calculations use 0.001 Å for space-group recognition. The standalone
Phonopy ABACUS interface works in Bohr, so ZStar converts this distance at
the interface. ZStar retains the setting stored with an existing displacement
set. Reusing a directory cannot change the ensemble that generated its forces.

For a rounded lattice the Cartesian matrices derived directly from fractional
rotations can lose orthogonality. ZStar constructs every rotation in the same
group-invariant metric. This preserves group products, the input cell, atom
positions, species and the site permutations. An invalid atom mapping or a
large lattice mismatch still stops preparation. The symmetry report in
`.zstar/symmetry.json` records the residuals.

[Regression tests](../../tests/test_symmetry_policy.py) cover the following
plans for the specified cells. Counts exclude the undisplaced reference.

| Geometry | Symmetry operations | Displacements |
|---|---:|---:|
| 3C-SiC | 24 | 2 |
| Archived tetragonal HfO₂ | 16 | 4 |
| Archived tetragonal BaTiO₃ | 8 | 8 |
| Triclinic two-atom control | 1 | 12 |
| Rounded Li₂ZnCl₄, mp-22961 | 48 | 4 |
| Same Li₂ZnCl₄ with one site displaced by (0.011, 0.006, 0.003) Å | 2 | 50 |

The last two checks use an external STRU. To reproduce them, point
`ZSTAR_MP22961_STRU` at the original 14-atom input and run
`python -m pytest -q tests/test_symmetry_policy.py -k mp22961`.
The tests skip these two cases when the file is absent. No electronic
structure calculation is required. The distorted cell retains one mirror.
No finite tolerance can distinguish all physical distortions from rounding.
For strain-constrained structures use the actual constrained geometry.

## Nonmagnetic LCAO text matrices

The [SiC example](../../examples/3D_Bulk/SiC) supplies the structure and
basis assets. The compatibility check used PBE, SG15 pseudopotentials, 7 au
orbitals, a 100 Ry cutoff, a Γ-centered 3 × 3 × 3 mesh, a 10⁻⁸ SCF threshold
and PYATB 1.1.2. The reference and both displacements used matching INPUT,
STRU and KPT files across builds. The three stages passed the occupation
checks. The grid is intended for interface testing.

The table shows maximum absolute differences relative to
[3.10.1 LTS](https://github.com/deepmodeling/abacus-develop/tree/0d967f1f1bc39c16e3bf435e5f02281c72daaf05)
with native FFTW3. Each comparison uses all components of the projected Born
and electronic dielectric tensors and all three optical Γ frequencies.

| ABACUS build | Born charge (e) | Electronic dielectric tensor | Optical frequency (THz) |
|---|---:|---:|---:|
| 3.10.0 LTS | 1.42 × 10⁻¹⁴ | 0 | 0 |
| [3.11.0-beta16 b919f60](https://github.com/deepmodeling/abacus-develop/tree/b919f607d1d6a13da6e805d461db9289a4938311) | 9.68 × 10⁻⁷ | 3.10 × 10⁻⁷ | 7.15 × 10⁻⁶ |

A second [develop build at 4b32820](https://github.com/deepmodeling/abacus-develop/tree/4b3282087f7912de9d372bb5637d0836a3df4d62)
also reports 3.11.0-beta16. A fresh calculation using the same three structures
reproduced the first develop build's raw and projected charges, dielectric
tensor and optical frequencies. All four builds passed ABACUS input validation
with the standard, explicit-precision and disabled matrix output settings.

The 0.4.1 wheel replayed the saved calculations from all four builds.
For each build, the BORN file matched its reference byte for byte. The
raw and projected charges and frequencies matched the corresponding
reference results. This covers the nonmagnetic LCAO text-CSR workflow. Spin-polarized, spinor and binary
matrix formats need separate validation.

See [output filenames and troubleshooting](../workflow_diagnostics.md)
and the [matrix-format tests](../../tests/test_abacus_compat.py).
