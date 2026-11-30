# Paper Figure Archive

This directory contains the source data and Python scripts used for the
figures in the ZStar CPC manuscript. The archive reproduces
the plotted figures; it does not redistribute full ABACUS calculation folders
or remote scratch output. Curated inputs and compact reference records are
now available in the public repository `examples/` tree.

## Figures

### Unified workflow efficiency

![Measured Separate and Unified workflow costs](unified_efficiency_benchmarks.png)

The paired bars reproduce the measured total solver core-hours in manuscript
Tables 15 and 16. Panel (a) compares Separate and Unified BEC/APT plus
Gamma-point phonon calculations for ten systems; panel (b) extends the same
accounting to combined IR and Raman workflows in 3D, 2D, 1D, and 0D. Each
Separate bar is normalized to 100%, numbers inside the bars give absolute CPU
core-hours, and right-hand labels give the `Separate / Unified` speedup.

The sole numerical input is
`source_data/unified_efficiency_benchmarks.csv`. Rebuild the vector and raster
outputs with:

```bash
python docs/paper_figures/plot_unified_efficiency.py
```

### One-dimensional Sb2S3 spectroscopy

![Sb2S3 chain, IR and Raman comparison](../../examples/IR_Raman_Spectra/Nanowire_Sb2S3/results/comparison/Sb2S3_IR_Raman_comparison_with_structure.png)

This historical three-panel preview is retained for inspection; the manuscript
now includes Sb2S3 as the third row of its four-row composite. It shows three repeats of
the optimized isolated chain at equal geometric scale, total IR (red), and
non-resonant Raman (blue). Gray curves retain the original sampled
CRYSTAL/B3LYP-D3(BJ) data in
[Ulian's dataset](https://doi.org/10.17632/6tntvw37tr.1); no associated journal
article has been verified. ZStar uses ABACUS+PYATB/PBE-D3(BJ). Relative Raman
intensities disagree; normalization does not constitute intensity validation.

From the repository root:

```bash
python tools/shared_response/plot_sb2s3_comparison.py examples/IR_Raman_Spectra/Nanowire_Sb2S3 --packaged --with-structure
```

PDF and SVG are produced alongside the PNG. For manuscript use, obtain the
number for `Ulian2026Sb2S3Data` from `reference_numbers.json`, pass it through
`--reference-label`, and copy
the resulting PDF to the TeX directory as `Figure_Sb2S3_1D_spectroscopy.pdf`.
The standalone plot instead uses its local `Ref. [1]`. The numerical source,
reference samples and tensor comparison metadata reside in the case's `results/`.

### BEC and molecular APT literature validation

![BEC and molecular APT validation](bec_validation_across_dimensions.png)

The six panels follow the manuscript's main validation order: cubic BaTiO3
and tetragonal HfO2 (Bulk), monolayer hBN and alpha-In2Se3 (2D), and isolated
H2O and CH4 (Molecular). Filled circles are ZStar ABACUS+PYATB values; open
symbols are values transcribed from the cited literature. The comparison is
organized by phase, thickness, tensor frame, calculator, and functional rather
than by a cross-code percentage error. The Wu alpha-In2Se3 values are marked as
bilayer thickness context, and the near-zero CH4 GAPT signs are interpreted as
method-sensitive rather than as a strict sign benchmark.

`source_data/bec_literature_benchmark.csv` is the sole numerical input to this
figure. Every literature row includes its DOI, software or numerical method,
exchange-correlation approximation, structure, component, value, and whether
it is a direct comparison or contextual evidence.

### IR/Raman spectroscopy across dimensionalities

![IR/Raman spectroscopy across dimensionalities](manuscript_spectroscopy.png)

This preview shows Figure 10 from [arXiv:2609.16802v3](https://arxiv.org/abs/2609.16802v3),
including its LaTeX citation labels. The panels compare ABACUS
and VASP spectra with Ohnishi et al. for HfO2, Ulian and Valdre for MoS2,
the Ulian CRYSTAL curves for Sb2S3, and Yadavalli et al. for CH4.
The Sb2S3 VASP IR spectrum uses finite-displacement BECs. Reference markers
show frequencies, while the reference curves for Sb2S3 also show intensity.

The [earlier plotting benchmark](Figure_10_Spectroscopy_four_dimensions.png)
follows the order tetragonal HfO2 (`3D,
bulk`), monolayer MoS2 (`2D, slab`), isolated Sb2S3 (`1D, nanowire`), and
CH4 (`0D, molecule`). Each row pairs an author-supplied VESTA structure view
with IR and Raman spectra. HfO2 compares ZStar (ABACUS) with ZStar (VASP,
DFPT) at PBEsol; their 15 optical frequencies differ by 4.31 cm-1 on average.
The MoS2 row separates in-plane and out-of-plane IR as well as ordinary and
tilted-optics Raman. Its VASP/PBE-D3(BJ) mode frequencies are compared with
frequency-only literature markers from Ulian and Valdre
([doi:10.1107/S1600576723002571](https://doi.org/10.1107/S1600576723002571)).
Dashed reference markers in the MoS2 and CH4 rows do not encode intensity.

Sb2S3 compares original sampled CRYSTAL/B3LYP-D3(BJ) IR and Raman curves
with ZStar (ABACUS). Its Raman panel separates axial `zz` and crossed `yz`
channels. The ZStar transverse response is from self-consistent finite fields;
the axial component remains zero-field. Each route uses its own axial maximum
to normalize both channels, preserving their within-route intensity ratio.
The [finite-field audit](../../examples/IR_Raman_Spectra/Nanowire_Sb2S3/results/local_field_screened/README.md)
records the tensor provenance and the limits of this cross-method comparison.
No peak positions are shifted.

Rebuild the earlier benchmark PDF, PNG, and SVG from the retained compact data with
`python docs/paper_figures/plot_figure10_directional.py --repo . --out docs/paper_figures`.
The script reads reference indices from `reference_numbers.json`, which must
match the bibliography for the snapshot being reproduced.

### Static and frequency-dependent dielectric response

![Bulk and two-dimensional dielectric response](dielectric_response_examples.png)

The four panels show the real and imaginary parts of the total bulk
permittivity of tetragonal HfO2 and the total sheet polarizability of
monolayer hBN. Both include electronic and phonon contributions.
The static HfO2 tensor has diagonal components 75.761, 75.761, and 18.045.
For hBN, `alpha_2D / epsilon_0` is 18.026 Angstrom in plane and 4.545
Angstrom out of plane. See the [dielectric guide](../dielectric_response.md)
for commands and input files. Both cases use Lorentzian damping of 8 cm-1.
Regenerate the figure and its data exports with:

```bash
python docs/paper_figures/plot_dielectric_response.py
```

### Molecular IR/Raman validation overview

![Molecular IR/Raman validation overview](molecular_validation_overview.png)

This five-panel figure combines the CH4 and CO2 benchmarks. Panels a and b
quantify agreement with NIST fundamentals and signed frequency errors; panel c
shows the complementary IR/Raman selection rules; panels d and e present the
normalized calculated spectra against NIST reference lines. All seven mode
families lie within 4.70% without empirical frequency scaling.

### Tetragonal BaTiO3 mode spectroscopy

![Tetragonal BaTiO3 mode spectroscopy](bto_mode_spectroscopy.png)

The figure connects Gamma-point irreducible representations, atom-resolved
eigenvector participation, directional IR response, and a full Placzek Raman
spectrum. All ten positive-frequency optical modes were included. The Raman
tensors were obtained from 20 completed positive/negative normal-coordinate
electronic-response calculations. In particular, the 293.38 cm-1 `B1` mode is
Raman active but has zero IR mode charge.

This archived figure is now a software and selection-rule diagnostic only.
The same eigensystem contains a doubly degenerate -167.01 cm-1 instability,
which the older positive-frequency plotting path omitted. It is therefore not
used as a physical spectrum benchmark in the manuscript's cross-dimensional
figure; stable tetragonal HfO2 is used for the Bulk row instead.

### Alpha-In2Se3 hybrid 2D polarization

![Alpha-In2Se3 hybrid 2D polarization](in2se3_hybrid_polarization.png)

The figure shows the dimensional split used for a slab: in-plane BEC rows come
from Berry-phase polarization, whereas the open-direction row comes from the
total dipole of charge-density cubes. The retained PBEsol calculation uses a
cell-relaxed monolayer. A +0.01 Angstrom In(1) displacement gives
`delta p_z = 0.003494009 e Angstrom` and a raw
`Z*_zz = 0.349400861 e`; the site-resolved panel uses the final
symmetry-reconstructed and acoustic-sum-corrected tensors.

### Representative 2D electrostatic-potential diagnostics

![Representative 2D electrostatic-potential diagnostics](potential_examples_2d.png)

The figure contrasts a nonpolar MoS2 slab, whose two local vacuum plateaus
differ by only `-1.65e-5 eV`, with polar alpha-In2Se3, whose opposite-surface
vacuum levels differ by `1.220812 eV`. The revised side-vacuum estimator uses
0.75 Angstrom local windows adjacent to the two surface exclusion boundaries,
so a dipole-correction reset elsewhere in the vacuum is not averaged into a
surface plateau. The four lower panels compare polar GeS and its fixed-ion
inversion-symmetric reference. Both maps tile the computed unit cell 3x3,
mark the central cell, and share one color scale. Directional profiles and
mirror-odd components use common ordinate limits. The optimized mirror
residual is 0.0983 for the polar state and 2.36e-8 for the nonpolar reference.
The latter is a separately converged SCF, not a proven transition state;
potential extrema are not identified with electronic charge centers.

Rebuild only this figure, preserving author-edited artwork in other figures:

```bash
python -m docs.paper_figures.make_validation_figures --potential-only
```

### CO2 molecular IR/Raman benchmark

![CO2 molecular IR/Raman benchmark](co2_molecular_benchmark.png)

The two panels show the normalized spectra from the production `--dim 0`
workflow and NIST CCCBDB fundamental frequencies. The calculation recovers
the doubly degenerate IR-active bend at 635.64 cm-1, the Raman-only symmetric
stretch at 1331.99 cm-1, and the IR-only asymmetric stretch at 2381.04 cm-1.
`plot_co2_molecular_benchmark.py` rebuilds the PNG, PDF, and SVG from the four
compact CSV/DAT source files.

## Rebuild

From an installed source checkout:

```bash
python -m pip install -e .
python docs/paper_figures/make_validation_figures.py
python docs/paper_figures/plot_co2_molecular_benchmark.py
python docs/paper_figures/plot_molecular_validation_overview.py
python docs/paper_figures/plot_unified_efficiency.py
python docs/paper_figures/plot_spectroscopy_across_dimensions.py \
  --reference-map docs/paper_figures/reference_numbers.json \
  --sb2s3-case examples/IR_Raman_Spectra/Nanowire_Sb2S3 \
  --sb2s3-image docs/paper_figures/source_data/structure_images/Sb2S3.png
```

The main script writes PNG (400 dpi), vector PDF, editable SVG, and
LZW-compressed TIFF (600 dpi) files. The CO2 script writes PNG (300 dpi), PDF,
and SVG. `figure_manifest.json` records the plotting backend, reported values,
source-data sizes, and SHA-256 hashes.

## Data Boundaries

- `source_data/bto/` contains the Gamma-point Phonopy data, irreducible
  representations, IR mode table/spectrum, and full Raman table/tensors/spectrum.
- `source_data/bec_literature_benchmark.csv` contains the plotted ZStar and
  literature BEC/APT values together with DOI and method provenance.
- `source_data/unified_efficiency_benchmarks.csv` contains the task counts,
  measured core-hours and reported speedups from manuscript Tables 15 and 16.
- `source_data/in2se3/` contains the Gamma-point Phonopy data, corrected BEC
  tensors, and the derived planar charge-difference profile and dipole summary.
- `source_data/potential/` contains compact slab-normal profiles, local
  two-sided vacuum diagnostics, one SnS planar map, lattice-direction profiles,
  and path-free calculation metadata.
- `source_data/co2/` contains the mode tables and normalized IR/Raman curves
  from the completed PBE molecular benchmark.
- `source_data/molecular/` contains the shared CH4/CO2 benchmark table plus
  the production mode tables and normalized spectra used by the overview.
- `source_data/gaas_nanowire/` contains the public structure provenance,
  Gamma-point modes and irreducible representations, the full eight-decimal
  hybrid BEC tensors, all-mode IR data, the selected-mode Raman data, and a
  hash-based ABACUS/PYATB--VASP comparison record.
- `source_data/hbn/` contains the sanitized reference structure and compact IR
  and Raman outputs from the fresh two-dimensional validation workflow.
- `source_data/mos2/` contains the PBE+D3(BJ) reference structure, Gamma-point modes
  and irreducible representations, complete IR/Raman tables and spectra,
  direct-static Raman tensors, and path-free calculation metadata.
- `source_data/hfo2/` contains the exact PBEsol/TZDP 9-au P42/nmc structure,
  full eight-decimal BEC tensors, Gamma-point modes and irreducible
  representations, complete IR/Raman tables and spectra, total complex
  dielectric response, symmetry report, and compact provenance used by the
  Bulk row.
- `source_data/sic/` contains the VASP/PBE 3C-SiC POSCAR, unified result JSON,
  and compact IR/Raman mode tables and spectra retained for calculator-backend
  validation.
- `source_data/pto/` retains the earlier PBEsol P4mm validation closure as an
  archived regression record; it is no longer used by the main Bulk row.
- `source_data/structure_images/` contains the author-supplied lossless
  VESTA screenshots embedded in the cross-dimensional and BEC structure figures.
- Raw ABACUS folders and charge-density cubes remain outside Git because they
  are large calculation artifacts. The compact profile records the values used
  in the figure, including a dipole closure error of
  `5.1e-13 e Angstrom` for the manuscript In(2) profile-to-volume check.
- Regenerate `reference_numbers.json` from the matching final `.bbl` using
  `tools/shared_response/bibliography_labels.py` whenever citation order changes.
  The four-row plot preserves the author's structure layout and uses these keys
  rather than hard-coded citation numbers.
- Historical provenance records may retain their original source paths; no
  plotting input requires access to a private cluster directory.
