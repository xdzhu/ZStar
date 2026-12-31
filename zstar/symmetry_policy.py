"""Space group recognition and common Cartesian representations."""
from __future__ import annotations

import numpy as np

BOHR_ANGSTROM = 0.529177210903
DEFAULT_SYMPREC = 1.0e-3  # Angstrom
MAX_METRIC_ERROR = 1.0e-2  # dimensionless v2 pre-screen


def phonopy_length_unit(calculator: str | None) -> float:
    """Length in Angstrom of one native unit in the standalone Phonopy interface."""
    return BOHR_ANGSTROM if (calculator or "").lower() == "abacus" else 1.0


def phonopy_symprec(symprec_A: float, calculator: str) -> float:
    """Phonopy passes --tolerance directly to spglib in native cell units."""
    if not np.isfinite(symprec_A) or symprec_A <= 0:
        raise ValueError("Space-group tolerance must be finite and positive")
    return float(symprec_A) / phonopy_length_unit(calculator)


def cartesian_rotations(cell, rotations, *, diagnostics: dict | None = None) -> np.ndarray:
    """Use a single invariant metric and frame, preserving group products.

    Only the tensor representation changes. Neither the input cell nor the
    detected fractional operations are projected onto a different group.
    """
    rotations = np.asarray(rotations, dtype=float)
    if not len(rotations):
        raise ValueError("Empty space group")
    cartesian_basis = np.asarray(cell, dtype=float).T
    raw = cartesian_basis @ rotations @ np.linalg.inv(cartesian_basis)
    deviation = float(np.max(np.abs(raw.transpose(0, 2, 1) @ raw - np.eye(3))))
    if diagnostics is not None:
        diagnostics["max_orthogonality_error"] = deviation
    if not np.isfinite(deviation) or deviation > MAX_METRIC_ERROR:
        raise ValueError(
            "Incompatible lattice metric. Check cell units and the reference structure."
        )
    metric = cartesian_basis.T @ cartesian_basis
    invariant_metric = np.mean(rotations.transpose(0, 2, 1) @ metric @ rotations, axis=0)
    invariant_metric = 0.5 * (invariant_metric + invariant_metric.T)
    eigenvalues, eigenvectors = np.linalg.eigh(invariant_metric)
    if np.min(eigenvalues) <= 0.0 or not np.all(np.isfinite(eigenvalues)):
        raise ValueError("space-group invariant metric is not positive definite")
    metric_root = eigenvectors @ np.diag(np.sqrt(eigenvalues)) @ eigenvectors.T
    metric_inverse = np.linalg.inv(metric_root)
    # Polar factor of the map from the invariant metric frame to the
    # serialized Cartesian frame.  A single factor preserves group products.
    left, _singular, right = np.linalg.svd(cartesian_basis @ metric_inverse)
    cartesian_factor = left @ right
    frame = cartesian_factor @ metric_root
    result = frame @ rotations @ np.linalg.inv(frame)
    residual = np.max(np.abs(result.transpose(0, 2, 1) @ result - np.eye(3)))
    if not np.isfinite(residual) or residual > 1e-10:
        raise ValueError("Inconsistent group metric. Check the cell and symmetry operations.")
    if diagnostics is not None:
        diagnostics.update(
            orthogonalization_applied=bool(deviation > 1e-12),
            representation_error=float(residual),
            max_rotation_correction=float(np.max(np.abs(result - raw))),
        )
    return result


def displacement_plan(count: int, references: int = 0, *, shared: bool = False) -> None:
    """Report the size of an ensemble, including stages already completed."""
    reuse = " | reusing the BEC ensemble" if shared else ""
    print(
        f"[PLAN] Expected displacements: {count} | reference structures: {references} | "
        f"total structures: {count + references}{reuse}",
        flush=True,
    )
