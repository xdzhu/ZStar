"""ABACUS 3.10 LTS and 3.11 text outputs used by ZStar and PYATB."""
from __future__ import annotations

from contextlib import ExitStack
import hashlib
from heapq import merge
from itertools import groupby
import json
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

LEGACY = ("data-HR-sparse_SPIN0.csr", "data-SR-sparse_SPIN0.csr", "data-rR-sparse.csr")
MODERN = ("hrs1_nao.csr", "sr_nao.csr", "rrx_nao.csr", "rry_nao.csr", "rrz_nao.csr")
FINAL_STRUCTURES = ("STRU_ION_D", "STRU_FINAL", "STRUC/STRU_FINAL")


def select_stage_files(stage: Path, files: list[Path]) -> list[Path]:
    """Use the declared output suffix, or a single unambiguous output directory."""
    if not files:
        return []
    for name in ("INPUT", "INPUT-scf"):
        control = stage / name
        if not control.is_file():
            continue
        match = re.search(r"(?im)^[ \t]*suffix[ \t]+([^#\s]+)", control.read_text(encoding="utf-8"))
        if match:
            folder = stage / f"OUT.{match[1]}"
            selected = [f for f in files if f.parent == folder]
            if selected:
                return sorted(selected)
            if any(f.parent != stage for f in files):
                raise ValueError(f"ABACUS INPUT selects {folder}, found only other output files")
        break
    if len({f.parent for f in files}) > 1:
        raise ValueError(f"Ambiguous ABACUS output directories in {stage}. Check INPUT suffix.")
    return sorted(files)


def charge_files(stage: Path, *, include_direct: bool = False) -> list[Path]:
    """Identify final densities and restarts together, excluding initialization cubes."""
    folders = list(stage.glob("OUT.*"))
    if include_direct:
        folders.append(stage)
    candidates = [
        p
        for folder in folders
        for pattern in ("SPIN*_CHG.cube", "chg.cube", "chgs[1-4].cube", "*-CHARGE-DENSITY.restart")
        for p in folder.glob(pattern)
        if p.is_file() and p.stat().st_size
    ]
    files = select_stage_files(stage, candidates)
    cubes = [f for f in files if f.suffix == ".cube"]
    if len({f.name.startswith("SPIN") for f in cubes}) > 1:
        raise ValueError(f"Mixed LTS and develop charge cubes in {stage}")
    if len([f for f in files if f.suffix == ".restart"]) > 1:
        raise ValueError(f"Multiple ABACUS charge-density restarts in {stage}")
    return files


def occupation_file(output: Path) -> Path:
    files = [output / name for name in ("istate.info", "eig_occ.txt") if (output / name).is_file()]
    if len(files) > 1:
        raise ValueError(f"Mixed ABACUS occupation outputs in {output}")
    return files[0] if files else output / "istate.info"


def final_structure(stage: Path) -> Path | None:
    paths = {
        p.resolve()
        for folder in (stage, *stage.glob("OUT.*"))
        for name in FINAL_STRUCTURES
        if (p := folder / name).is_file()
    }
    if len(paths) > 1:
        raise ValueError(
            f"Expected at most one ABACUS relaxed structure STRU_ION_D or STRU_FINAL in {stage}"
        )
    return next(iter(paths), None)


def matrix_input(text: str, enabled=True) -> str:
    """The LTS spelling remains a text-CSR alias on develop. Never emit both."""
    pattern = re.compile(r"(?im)^[ \t]*(out_hsr|out_mat_hs2|out_mat_r)[ \t]+([^\n]*)$")
    values = {}
    for key, rest in pattern.findall(text):
        tokens = rest.split()
        values[key.lower()] = tokens[1] if len(tokens) > 1 and tokens[1].isdigit() else ""
    text = pattern.sub("", text).rstrip() + "\n"
    for key in ("out_mat_hs2", "out_mat_r"):
        precision = values.get("out_hsr" if key == "out_mat_hs2" and "out_hsr" in values else key)
        text += (
            f"{key:<20}{int(enabled)}" + (f" {precision}" if precision and enabled else "") + "\n"
        )
    return text


def matrix_sources(output: Path):
    modern = [output / name for name in MODERN]
    legacy = [output / name for name in LEGACY]
    if any(p.exists() for p in modern):
        if any(p.exists() for p in legacy):
            raise ValueError(f"Mixed LTS and develop matrix outputs in {output}")
        return modern
    return legacy


def _header(handle):
    step = handle.readline().split()
    if len(step) < 2 or step[0] != "Ionic_Step":
        raise ValueError(f"Unsupported ABACUS CSR header in {handle.name}")
    handle.readline()
    try:
        ionic_step = int(step[1])
        spin, index, n, count = [int(handle.readline().split()[0]) for _ in range(4)]
    except (IndexError, ValueError) as exc:
        raise ValueError(f"Incomplete ABACUS CSR header in {handle.name}") from exc
    if ionic_step < 1 or spin != 1 or index != 1 or n <= 0 or count < 0:
        raise ValueError("Expected single-spin ABACUS text CSR matrices")
    # Skip the embedded cell, then stop at the CSR legend before reading R.
    for line in handle:
        if "CSR Format" in line:
            return ionic_step, n, count
    raise ValueError(f"Missing CSR format marker in {handle.name}")


def _blocks(handle, n, count):
    tokens = (token for line in handle for token in line.partition("#")[0].split())

    def take():
        token = next(tokens, None)
        if token is None:
            raise ValueError(f"Truncated CSR data in {handle.name}")
        return token

    previous = None
    for _ in range(count):
        r = tuple(int(take()) for _ in range(3))
        nnz = int(take())
        if (previous is not None and r <= previous) or not 0 <= nnz <= n * n:
            raise ValueError(f"Invalid CSR block in {handle.name}")
        previous = r
        values = [take() for _ in range(nnz)]
        if not all(math.isfinite(float(v)) for v in values):
            raise ValueError(f"Non-finite CSR data in {handle.name}")
        values = " ".join(values)
        columns = [int(take()) for _ in range(nnz)]
        pointers = [int(take()) for _ in range(n + 1)]
        if (
            any(c < 0 or c >= n for c in columns)
            or pointers[0]
            or pointers[-1] != nnz
            or any(a > b for a, b in zip(pointers, pointers[1:]))
        ):
            raise ValueError(f"Invalid CSR indices in {handle.name}")
        body = (
            (
                values
                + "\n"
                + " ".join(map(str, columns))
                + "\n"
                + " ".join(map(str, pointers))
                + "\n"
            )
            if nnz
            else ""
        )
        yield r, nnz, body
    if next(tokens, None) is not None:
        raise ValueError(f"Unexpected extra CSR records in {handle.name}")


def _tagged_blocks(channel, handle, header):
    for r, nnz, body in _blocks(handle, *header[1:]):
        yield r, channel, f"{nnz}\n{body}"


def _write_legacy_matrices(inputs, outputs):
    """Keep the union of R vectors. Develop omits zero blocks separately for H, S and r."""
    headers = [_header(f) for f in inputs]
    if len({h[:2] for h in headers}) != 1 or len(set(headers[2:])) != 1:
        raise ValueError("Inconsistent ABACUS matrix dimensions, ionic steps or position blocks")
    step, n, _ = headers[0]
    if not headers[0][2] or not headers[1][2]:
        raise ValueError("Missing Hamiltonian or overlap matrix blocks")
    offsets = []
    for out, label in zip(outputs, ("H", "S", "r")):
        out.write(
            f"STEP: {step-1}\nMatrix Dimension of {label}(R): {n}\n"
            f"Matrix number of {label}(R): "
        )
        offsets.append(out.tell())
        out.write(f"{0:20d}\n")
    streams = [_tagged_blocks(i, f, headers[i]) for i, f in enumerate(inputs)]
    count = 0
    for r, records in groupby(merge(*streams), key=lambda record: record[0]):
        blocks = {i: body for _, i, body in records}
        if len(blocks.keys() & {2, 3, 4}) not in (0, 3):
            raise ValueError("Inconsistent lattice vectors for position matrices")
        vector = " ".join(map(str, r))
        for i in (0, 1):
            outputs[i].write(vector + " " + blocks.get(i, "0\n"))
        outputs[2].write(vector + "\n")
        for i in (2, 3, 4):
            outputs[2].write(blocks.get(i, "0\n"))
        count += 1
    for out, offset in zip(outputs, offsets):
        out.seek(offset)
        out.write(f"{count:20d}")


def _matrix_signature(paths):
    """Fingerprint the actual CSR streams with bounded memory.

    Shared filesystems may give successive equal-size writes the same mtime.
    Check both the native data and the converted view before cache reuse.
    """
    records = []
    for path in paths:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        records.append((path.name, digest.hexdigest()))
    return records


def pyatb_matrices(output: Path):
    """Translate five native CSR streams to an aligned three-file PYATB view."""
    paths = matrix_sources(output)
    if len(paths) == 3:
        return paths
    if (output / "hrs2_nao.csr").exists():
        raise ValueError("Spin-polarized develop CSR conversion is unsupported")
    folder = output.parent / ".zstar" / "pyatb-csr" / output.name
    folder.mkdir(parents=True, exist_ok=True)
    targets = [folder / name for name in LEGACY]
    # Band, polarization and dielectric stages often share one large export.
    marker = folder / "aligned-v2.json"
    sources = _matrix_signature(paths)
    if marker.is_file() and all(p.is_file() for p in targets):
        expected = json.dumps([sources, _matrix_signature(targets)]).encode("utf-8")
        if marker.read_bytes() == expected:
            return targets
    with TemporaryDirectory(dir=folder) as tmp:
        with ExitStack() as stack:
            inputs = [stack.enter_context(p.open(encoding="utf-8")) for p in paths]
            outputs = [
                stack.enter_context((Path(tmp) / p.name).open("w", encoding="utf-8"))
                for p in targets
            ]
            _write_legacy_matrices(inputs, outputs)
        if _matrix_signature(paths) != sources:
            raise ValueError("ABACUS matrix files changed during conversion")
        generated = [Path(tmp) / target.name for target in targets]
        saved = Path(tmp) / marker.name
        saved.write_text(json.dumps([sources, _matrix_signature(generated)]), encoding="utf-8")
        for source, target in zip(generated, targets):
            os.replace(source, target)
        os.replace(saved, marker)
    return targets


def infer_pyatb_valence(stage: str | Path) -> tuple[float, ...]:
    """Infer PYATB species valences from STRU-referenced UPF files."""

    from .density_adapters import _upf_z_valence

    root = Path(stage).resolve()
    pseudo_dir = root
    if (root / "INPUT").is_file():
        match = re.search(
            r"(?im)^[ \t]*pseudo_dir[ \t]+([^#\s]+)", (root / "INPUT").read_text(encoding="utf-8")
        )
        if match:
            pseudo_dir = root / Path(match[1]).expanduser()
    lines = (root / "STRU").read_text(encoding="utf-8").splitlines()
    values: list[float] = []
    in_species = False
    section_names = {
        "ATOMIC_SPECIES",
        "NUMERICAL_ORBITAL",
        "ABFS_ORBITAL",
        "LATTICE_CONSTANT",
        "LATTICE_VECTORS",
        "ATOMIC_POSITIONS",
        "NUMERICAL_DESCRIPTOR",
    }
    for raw in lines:
        fields = raw.split("#", 1)[0].split()
        if not fields:
            continue
        key = fields[0].upper()
        if key in section_names:
            if in_species and key != "ATOMIC_SPECIES":
                break
            in_species = key == "ATOMIC_SPECIES"
            continue
        if in_species:
            if len(fields) < 3:
                break
            pseudo = Path(fields[2]).expanduser()
            if not pseudo.is_absolute():
                pseudo = pseudo_dir / pseudo
            values.append(_upf_z_valence(pseudo))
    if not values:
        raise ValueError("cannot infer PYATB valence list from STRU; pass --valence")
    return tuple(values)


def adapt_pyatb_input(output: Path, path: Path):
    if not path.is_file():
        return
    if not (output / MODERN[0]).is_file() and (output / "running_scf.log").exists():
        return
    text = path.read_text(encoding="utf-8")
    if not re.search(r"(?im)^\s*HR_route\s+", text):
        return
    # Older pyatb_input searches beside STRU. A private view may therefore
    # contain an empty valence_e placeholder. Read the actual staged UPFs.
    placeholder = r"(?im)^([ \t]*valence_e[ \t]*)((?:#.*)?)$"
    if re.search(placeholder, text):
        charges = infer_pyatb_valence(output.parent)
        if not all(v > 0 and v.is_integer() for v in charges):
            raise ValueError("PYATB requires positive integer valences")
        values = " ".join(str(int(v)) for v in charges)
        text = re.sub(placeholder, lambda m: m[1].rstrip() + " " + values, text)
    for key, value in zip(("HR_route", "SR_route", "rR_route"), pyatb_matrices(output)):
        text = re.sub(rf"(?im)^([ \t]*{key}[ \t]+).*", lambda m: m[1] + str(value), text)
    path.write_text(text, encoding="utf-8")


def pyatb_source(stage: Path) -> Path:
    """Build the input view required by legacy pyatb_input without editing OUT.*."""
    from .insulation import parse_abacus_occupation_gap

    stage = stage.resolve()
    echoes = select_stage_files(
        stage, list(stage.glob("OUT.*/INPUT.info")) + list(stage.glob("OUT.*/INPUT"))
    )
    infos = [p for p in echoes if p.name == "INPUT.info"]
    if not infos:
        # LTS pyatb_input expects running_scf.log even after ionic relaxation.
        logs = list(stage.glob("OUT.*/running_relax.log")) + list(
            stage.glob("OUT.*/running_cell-relax.log")
        )
        if not logs:
            return stage
        if len(logs) != 1 or list(stage.glob("OUT.*/running_scf.log")):
            raise ValueError(f"Ambiguous ABACUS outputs in {stage}")
        view = stage / ".zstar" / "pyatb-source"
        echo = view / logs[0].parent.name
        echo.mkdir(parents=True, exist_ok=True)
        for name in ("INPUT", "STRU"):
            (view / name).write_bytes((stage / name).read_bytes())
        (echo / "INPUT").write_bytes((logs[0].parent / "INPUT").read_bytes())
        (echo / "running_scf.log").write_bytes(logs[0].read_bytes())
        return view
    if len(infos) != 1:
        raise ValueError(f"Ambiguous ABACUS outputs in {stage}")
    output = infos[0].parent
    if (output / "INPUT").exists():
        raise ValueError(f"Mixed ABACUS input echoes in {output}")
    log = output / "running_scf.log"
    if not log.is_file():
        log = output / "running_relax.log"
    if not log.is_file():
        log = output / "running_cell-relax.log"
    raw = log.read_text(encoding="utf-8", errors="replace")
    settings = infos[0].read_text(encoding="utf-8")
    number = r"([-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?)"

    def last(pattern, text=raw):
        hits = re.findall(pattern, text, re.I | re.M)
        if not hits:
            raise ValueError(f"Missing ABACUS metadata {pattern} in {output}")
        return hits[-1]

    fermi = last(r"(?:#FERMI ENERGY#|E_?FERMI\s*=)\s*" + number)
    energy = last(r"!FINAL_ETOT_IS\s+" + number)
    spin = int(last(r"^\s*nspin\s+(\d+)", settings))
    if spin != 1:
        raise ValueError("Develop PYATB adapter requires a spin-degenerate calculation")
    gap = parse_abacus_occupation_gap(occupation_file(output))
    if not gap or not gap["occupied_band_count_consistent"] or gap["fractional_occupation_count"]:
        raise ValueError(f"Cannot assign a closed occupied manifold in {output}")
    occupied = gap["occupied_band_count"]
    nelec = last(r"(?:number of electrons|nelec now)\s*:?=\s*" + number)
    if not math.isclose(float(nelec), 2 * occupied, abs_tol=1e-6):
        raise ValueError(f"ABACUS electron count conflicts with occupations in {output}")
    bands = last(r"\bNBANDS\)?\s*=\s*(\d+)")
    view = stage / ".zstar" / "pyatb-source"
    echo = view / output.name
    echo.mkdir(parents=True, exist_ok=True)
    (view / "INPUT").write_text((stage / "INPUT").read_text(encoding="utf-8"), encoding="utf-8")
    (view / "STRU").write_bytes((stage / "STRU").read_bytes())
    settings = re.sub(r"(?im)^(\s*latname\s+)user_defined_lattice\b", r"\1none", settings)
    for key in ("pseudo_dir", "orbital_dir"):
        match = re.search(rf"(?im)^[ \t]*{key}[ \t]+([^#\s]+)", settings)
        directory = (stage / (match[1] if match else ".")).resolve()
        settings = re.sub(rf"(?im)^[ \t]*{key}\b.*$", "", settings)
        settings += f"\n{key} {directory}\n"
    (echo / "INPUT").write_text(settings, encoding="utf-8")
    # Translate the converged record only. The original log remains authoritative.
    (echo / "running_scf.log").write_text(
        f"!FINAL_ETOT_IS {energy} eV\nEFERMI = {fermi} eV\noccupied bands = {occupied}\n"
        f"NBANDS = {bands}\nnelec now := {nelec}\n",
        encoding="utf-8",
    )
    return view
