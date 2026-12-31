"""Write ABACUS structures in the strict form expected by Phonopy."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path
import re

import numpy as np

from .stru_analyzer import stru_analyzer


def uses_split_cli() -> bool:
    """Phonopy 4 moved structure setup and force collection to phonopy-init."""
    return int(version("phonopy").split(".", 1)[0]) >= 4


def write_phonopy_compatible_stru(
    source: str | Path,
    destination: str | Path,
    *,
    include_magnetism: bool = True,
) -> None:
    """Normalize optional ABACUS coordinate fields for Phonopy."""

    (
        lattice_constant,
        lattice_vectors,
        element_symbols,
        element_atomnumber,
        coordinate_type,
        element_coordinates,
        element_movements,
        element_magnetisms,
        element_mass,
        element_pp,
        element_orb,
    ) = stru_analyzer(str(source))

    lines = ["ATOMIC_SPECIES\n"]
    for symbol, mass, pp in zip(element_symbols, element_mass, element_pp):
        lines.append(f"{symbol} {mass} {pp}\n")
    if any(element_orb):
        lines.append("\nNUMERICAL_ORBITAL\n")
        lines.extend(f"{orb}\n" for orb in element_orb)
    lines.extend(
        [
            "\nLATTICE_CONSTANT\n",
            f"{lattice_constant:.12f}\n",
            "\nLATTICE_VECTORS\n",
        ]
    )
    lines.extend(" ".join(f"{value:.12f}" for value in vector) + "\n" for vector in lattice_vectors)
    lines.extend(["\nATOMIC_POSITIONS\n", f"{coordinate_type}\n"])

    magnetic_values = [value for symbol in element_symbols for value in element_magnetisms[symbol]]
    magnetic_width = 3 if any(isinstance(value, list) for value in magnetic_values) else 1
    has_magnetism = any(
        any(abs(float(component)) > 0 for component in value)
        if isinstance(value, list)
        else abs(float(value)) > 0
        for value in magnetic_values
    )

    for symbol in element_symbols:
        lines.extend([f"\n{symbol}\n", "0.0\n", f"{element_atomnumber[symbol]}\n"])
        for coords, movement, magnetism in zip(
            element_coordinates[symbol],
            element_movements[symbol],
            element_magnetisms[symbol],
        ):
            line = " ".join(f"{value:.12f}" for value in coords)
            line += " m " + " ".join(str(int(value)) for value in movement)
            # Phonopy converts the coordinate rows to a rectangular NumPy
            # array.  If only magnetic atoms carry a ``mag`` field, mixed
            # magnetic/non-magnetic structures produce ragged rows and fail
            # before symmetry analysis.  Once any moment is present, emit the
            # same-width magnetic field for every atom, including explicit 0s.
            if include_magnetism and has_magnetism:
                values = magnetism if isinstance(magnetism, list) else [magnetism]
                if magnetic_width == 3:
                    values = list(values[:3]) + [0.0] * (3 - len(values[:3]))
                else:
                    values = values[:1]
                line += " mag " + " ".join(f"{float(value):g}" for value in values)
            lines.append(line + "\n")

    Path(destination).write_text("".join(lines), encoding="utf-8")


def restore_abacus_precision(paths: list[Path], plan: dict | None) -> None:
    """Recover the same displaced cells from Phonopy's full-precision plan.

    Phonopy 2.36 through 2.38.1 printed six decimals padded with zeros in
    STRU, including the lattice. Only repair newly generated ABACUS files
    that agree with that exact rounding envelope. Keep all magnetic fields,
    movement flags, basis and pseudopotential declarations.
    """
    header = (plan or {}).get("phonopy") or {}
    if not paths or not re.match(r"^2\.(?:36|37|38\.[01])(?:\.|$)", str(header.get("version"))):
        return
    if header.get("calculator") != "abacus" or plan["physical_unit"]["length"].lower() not in (
        "au",
        "bohr",
    ):
        raise ValueError("Unexpected ABACUS displacement plan units")
    points = plan["supercell"]["points"]
    lattice = np.array(plan["supercell"]["lattice"], dtype=float)
    inverse = np.linalg.inv(lattice)
    reference = np.array([point["coordinates"] for point in points], dtype=float)

    def replace_vector(lines, line_number, exact, *, fractional=False):
        tokens = lines[line_number].split()
        written = np.array(tokens[:3], dtype=float)
        if fractional:
            exact = exact + np.rint(written - exact)
        if written.shape != (3,) or not np.allclose(written, exact, atol=5.00001e-7, rtol=0):
            raise ValueError("Generated STRU differs from phonopy_disp.yaml beyond rounding")
        lines[line_number] = " ".join([*(f"{x:.16g}" for x in exact), *tokens[3:]])

    for path in paths:
        if path.is_symlink():
            raise ValueError(f"Expected a newly generated STRU file at {path}")
        number = int(path.name.rsplit("-", 1)[1])
        entry = plan["displacements"][number - 1]
        atom = int(entry["atom"]) - 1
        if not 0 <= atom < len(points):
            raise ValueError(f"Invalid displacement atom for {path}")
        coordinates = reference.copy()
        coordinates[atom] += np.asarray(entry["displacement"], dtype=float) @ inverse
        lines = path.read_text(encoding="utf8").splitlines()
        if float(lines[lines.index("LATTICE_CONSTANT") + 1]) != 1.0:
            raise ValueError(f"Unexpected lattice scale in {path}")
        start = lines.index("LATTICE_VECTORS") + 1
        for i, vector in enumerate(lattice):
            replace_vector(lines, start + i, vector)
        start = lines.index("ATOMIC_POSITIONS") + 1
        if lines[start].strip() != "Direct":
            raise ValueError(f"Expected Direct coordinates in {path}")
        rows = iter(i for i in range(start + 1, len(lines)) if lines[i].strip())
        index = 0
        for row in rows:
            symbol = lines[row].strip()
            next(rows)  # Species magnetism.
            count = int(lines[next(rows)])
            for _ in range(count):
                if index >= len(points) or points[index]["symbol"] != symbol:
                    raise ValueError(f"Inconsistent atom order in {path}")
                replace_vector(lines, next(rows), coordinates[index], fractional=True)
                index += 1
        if index != len(points):
            raise ValueError(f"Incomplete atom list in {path}")
        path.write_text("\n".join(lines) + "\n", encoding="utf8")
