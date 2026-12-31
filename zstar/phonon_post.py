"""Collect finite-displacement forces and generate Gamma-point phonon data."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
from typing import Optional

import numpy as np
import yaml

from .symmetry_policy import DEFAULT_SYMPREC, phonopy_length_unit, phonopy_symprec
from .interoperability import validate_nac_model
from .phonopy_stru import uses_split_cli, write_phonopy_compatible_stru


def _dim_text(value) -> str:
    if isinstance(value, (list, tuple)):
        return " ".join(str(int(item)) for item in value)
    return str(value).strip()


def get_phonopy_params(
    yaml_file: str | Path = "phonopy_disp.yaml", *, calculator: str | None = None,
) -> tuple[str, Optional[float], Optional[str]]:
    """Read supercell dimensions, tolerance in Angstrom and group from Phonopy YAML."""

    path = Path(yaml_file)
    if not path.is_file():
        raise FileNotFoundError(f"Phonopy displacement metadata not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    configuration = (data.get("phonopy") or {}).get("configuration") or {}
    dim = configuration.get("dim")
    if dim is None:
        matrix = (data.get("supercell_matrix") or [])
        if len(matrix) == 3 and all(len(row) == 3 for row in matrix):
            dim = [matrix[index][index] for index in range(3)]
    if dim is None:
        raise ValueError(f"No supercell dimension was found in {path}")
    header = data.get("phonopy") or {}
    native_unit = phonopy_length_unit(header.get("calculator") or configuration.get("calculator") or calculator)
    tolerance = configuration.get("symmetry_tolerance", header.get("symmetry_tolerance"))
    space_group = (data.get("space_group") or {}).get("type")
    result = (
        _dim_text(dim),
        float(tolerance) * native_unit if tolerance is not None else None,
        str(space_group) if space_group is not None else None,
    )
    display_tolerance = "unspecified" if result[1] is None else f"{result[1]:.10g} A"
    print(
        "Detected Phonopy settings: "
        f"DIM={result[0]}, tolerance={display_tolerance}, space_group={result[2]}"
    )
    return result


def _run_phonopy(command: list[str], *, stage: str) -> None:
    print("$ " + " ".join(command))
    result = subprocess.run(command, text=True, capture_output=True)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    if result.returncode != 0:
        raise RuntimeError(
            f"Phonopy {stage} failed with exit code {result.returncode}"
        )


def _displacement_forces(calculator: str) -> list[Path]:
    """Read one force output per planned displacement in numerical order."""
    from .abacus_compat import select_stage_files
    from .phonon_workflow import validate_displacement_indices

    folders = sorted(
        (p for p in Path(".").glob("disp-*") if p.is_dir() and re.fullmatch(r"disp-\d+", p.name)),
        key=lambda p: int(p.name[5:]),
    )
    if not folders:
        raise FileNotFoundError("No disp-*/OUT*/running*.log or disp-*/vasprun.xml files found")
    validate_displacement_indices(Path("."), folders)
    logs = []
    for folder in folders:
        if calculator == "abacus":
            files = select_stage_files(folder, list(folder.glob("OUT*/running*.log")))
            scf = [path for path in files if path.name == "running_scf.log"]
            if scf:
                files = scf
        else:
            files = list(folder.glob("vasprun.xml"))
        if not files:
            raise FileNotFoundError(f"Missing {calculator} force output in {folder}")
        if len(files) != 1:
            raise ValueError(f"Ambiguous {calculator} force outputs in {folder}")
        logs.append(files[0])
    return logs


def run_eigen_irrep(
    f_stru: str = "STRU",
    symm_tol: Optional[float] = None,
    nac: bool = False,
    dim: Optional[str] = None,
    physical_dim: int = 3,
    nac_model: str = "gonze",
    q_direction: Optional[tuple[float, float, float]] = None,
) -> dict:
    """Collect forces and write Gamma eigenvectors plus irreducible modes."""

    from .shared_abacus import MANIFEST, collect_shared_abacus
    if Path(MANIFEST).is_file():
        if dim is not None and _dim_text(dim) != '1 1 1':
            raise ValueError('The Unified response ensemble contains Gamma forces only (DIM=1 1 1)')
        return collect_shared_abacus('.', forces_only=not nac, nac=nac, q_direction=q_direction)

    structure = Path(f_stru)
    if not structure.is_file():
        raise FileNotFoundError(f"Structure file not found: {structure}")
    structure_text = structure.read_text(encoding="utf-8", errors="ignore")
    calculator = "abacus" if "ATOMIC_SPECIES" in structure_text or structure.name.upper().startswith("STRU") else "vasp"
    dim_auto, tolerance_auto, space_group = get_phonopy_params(calculator=calculator)
    dimension = _dim_text(dim) if dim is not None else dim_auto
    tolerance = (
        float(symm_tol)
        if symm_tol is not None
        else (tolerance_auto if tolerance_auto is not None else DEFAULT_SYMPREC)
    )
    nac_method = None
    direction_args: list[str] = []
    if nac:
        nac_method = validate_nac_model(physical_dim, nac_model)
        if physical_dim in {1, 2}:
            raise NotImplementedError(
                f"dim={physical_dim} {nac_method} NAC requires a calculator/force-constant "
                "backend with a true low-dimensional Coulomb cutoff; Phonopy bulk NAC "
                "will not be substituted"
            )
        born_file = Path("BORN")
        if not born_file.is_file() or born_file.stat().st_size == 0:
            raise FileNotFoundError(
                "NAC requested but BORN is missing or empty in the phonon "
                "working directory. Copy the BEC workflow's BORN file here "
                "before running phonon post-processing."
            )
        if q_direction is not None:
            direction = np.asarray(q_direction, dtype=float)
            if direction.shape != (3,) or not np.all(np.isfinite(direction)):
                raise ValueError("q_direction must be a finite Cartesian three-vector")
            if np.linalg.norm(direction) <= 0.0:
                raise ValueError("q_direction must not be zero")
            direction_args = ["--q-direction", *(f"{value:.12g}" for value in direction)]
    tolerance_arg = f"--tolerance={phonopy_symprec(tolerance, calculator):.16g}"
    force_logs = _displacement_forces(calculator)
    split_cli = uses_split_cli()
    if split_cli and dimension.split() != dim_auto.split():
        raise ValueError("DIM differs from the prepared phonopy_disp.yaml")
    setup = "phonopy-init" if split_cli else "phonopy"
    _run_phonopy(
        [setup, "-f", *(str(path) for path in force_logs), tolerance_arg],
        stage="force collection",
    )

    # Phonopy 4 reads the prepared geometry and calculator from the YAML.
    # Preserve the traditional solver, use the new FORCE_SETS and keep NAC
    # opt-in even when the working directory already contains a BORN file.
    nac_args = []
    if nac:
        method = "GONZE" if nac_method == "bulk" else str(nac_method).upper()
        if not split_cli:
            nac_args.append("--nac")
        nac_args.extend([f"--nac-method={method}", *direction_args])
    elif split_cli:
        nac_args.append("--nonac")

    qpoint_structure = irrep_structure = structure
    temporary = []
    try:
        if split_cli:
            common = [
                "phonopy", "phonopy_disp.yaml", tolerance_arg,
                "--noreadfc", "--no-fc-symmetry", "--fc-calc=traditional", *nac_args,
            ]
            qpoint_command = [*common, "--pa=P"]
            irrep_command = common
        else:
            if calculator == "abacus":
                qpoint_structure = structure.with_name(f".{structure.name}.zstar-phonopy")
                irrep_structure = structure.with_name(f".{structure.name}.zstar-phonopy-irrep")
                temporary = [qpoint_structure, irrep_structure]
                write_phonopy_compatible_stru(structure, qpoint_structure)
                # Phonopy 2.38 rejects PRIMITIVE_AXES=auto with MAGMOM present.
                write_phonopy_compatible_stru(structure, irrep_structure, include_magnetism=False)
            common = ["phonopy", f"--dim={dimension}", tolerance_arg, f"--{calculator}", *nac_args]
            qpoint_command = [*common, "-c", str(qpoint_structure)]
            irrep_command = [*common, "-c", str(irrep_structure), "--qpoints=0 0 0"]

        _run_phonopy(
            [*qpoint_command, "-v", "--qpoints=0 0 0", "--eigenvectors"],
            stage="Gamma eigenvector calculation",
        )
        _run_phonopy(
            [*irrep_command, "--pa=auto", "--irreps=0 0 0 1e-3"],
            stage="irreducible-representation calculation",
        )
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)

    outputs = {
        "dimension": dimension,
        "symmetry_tolerance": tolerance,
        "space_group": space_group,
        "force_logs": len(force_logs),
        "qpoints": str(Path("qpoints.yaml").resolve()),
        "irreps": str(Path("irreps.yaml").resolve()),
        "nac": bool(nac),
        "physical_dimensionality": int(physical_dim),
        "nac_model": nac_method,
        "q_direction": None if q_direction is None else list(q_direction),
        "calculator": calculator,
    }
    print(f"Collected {len(force_logs)} force calculations.")
    return outputs


if __name__ == "__main__":
    run_eigen_irrep()
