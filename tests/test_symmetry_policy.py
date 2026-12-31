"""Regression tests for the shared symmetry policy and work estimates."""
import json
import os
from pathlib import Path

import numpy as np
from phonopy.structure.atoms import PhonopyAtoms
import pytest

from zstar.shared_response import make_phonopy, symmetry_operations
from zstar.symmetry_policy import DEFAULT_SYMPREC


def _plan(atoms, dimension=3):
    phonon = make_phonopy(atoms)
    assert phonon.symmetry.tolerance == DEFAULT_SYMPREC == 0.001
    operations = symmetry_operations(phonon, dimension=dimension)
    phonon.generate_displacements(distance=0.01, is_plusminus="auto")
    return operations, len(phonon.displacements)


@pytest.mark.parametrize(
    "name,group_size,count",
    [
        ("SiC", 24, 2),
        ("HfO2_t_TZDP", 16, 4),
        ("bto_tet_legacy", 8, 8),
        ("pto_legacy", 8, 8),
        ("hfo2_legacy", 16, 4),
        ("in2se3_legacy", 2, 20),
        ("hBN", 12, 2),
        ("MoS2_D3BJ", 12, 3),
        ("In2Se3_PBEsol", 6, 10),
        ("H2O_PBE", 4, 6),
        ("CH4_PBE", 24, 3),
    ],
)
def test_archived_default_plans(name, group_size, count):
    path = Path(__file__).parents[1] / "docs/research/shared_response/archive.json"
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    case = next(c for c in cases if c["name"] == name)
    g = case["structure"]
    atoms = PhonopyAtoms(
        symbols=g["symbols"], cell=g["cell_A"], scaled_positions=g["fractional_positions"]
    )
    ops, size = _plan(atoms, case["dimension"])
    assert (len(ops), size) == (group_size, count)
    if name == "in2se3_legacy":
        assert all(np.array_equal(p, np.arange(len(atoms))) for _, p in ops)


def test_in2se3_audit_uses_one_default_call(monkeypatch):
    from types import SimpleNamespace

    from tools.shared_response import audit_in2se3 as audit

    calls = []

    def identify(cell, *, symprec):
        calls.append(symprec)
        return SimpleNamespace(international="Cm", number=8)

    monkeypatch.setattr(audit.spglib, "get_symmetry_dataset", identify)
    atoms = SimpleNamespace(cell=None, scaled_positions=None, numbers=None)
    assert audit.symmetry_summary(atoms) == {"0.001": {"symbol": "Cm", "number": 8}}
    assert calls == [DEFAULT_SYMPREC]


def test_near_cubic_representation_is_closed_and_does_not_snap_cell(tmp_path):
    cell = np.diag([4.0, 4.00003, 3.99998])
    atoms = PhonopyAtoms(symbols=["Si"], cell=cell, scaled_positions=[[0, 0, 0]])
    ph = make_phonopy(atoms)
    ops = symmetry_operations(ph, diagnostics_path=tmp_path / "symmetry.json")
    data = json.loads((tmp_path / "symmetry.json").read_text())
    assert len(ops) == 48
    assert data["orthogonalization_applied"]
    assert data["max_orthogonality_error"] > 1e-7
    assert data["representation_error"] < 1e-12
    np.testing.assert_array_equal(ph.supercell.cell, cell)
    matrices = np.array([r for r, _ in ops])
    for r in matrices:
        np.testing.assert_allclose(r.T @ r, np.eye(3), atol=1e-12)
        distances = np.max(abs((r @ matrices)[:, None] - matrices), axis=(2, 3))
        assert distances.min(axis=1).max() < 1e-12


def test_triclinic_and_polar_distortions_are_preserved():
    low = PhonopyAtoms(
        symbols=["Si", "C"],
        cell=[[4, 0, 0], [0.31, 4.8, 0], [0.17, 0.52, 5]],
        scaled_positions=[[0, 0, 0], [0.233, 0.31, 0.487]],
    )
    ops, size = _plan(low)
    assert (len(ops), size) == (1, 12)
    # An off-centred B cation in a cubic metric breaks inversion.
    polar = PhonopyAtoms(
        symbols=["Ba", "Ti", "O", "O", "O"],
        cell=np.eye(3) * 4,
        scaled_positions=[
            [0, 0, 0],
            [0.5, 0.5, 0.505],
            [0, 0.5, 0.5],
            [0.5, 0, 0.5],
            [0.5, 0.5, 0],
        ],
    )
    ops, _ = _plan(polar)
    assert len(ops) == 8
    assert all(r[2, 2] > 0.999999 for r, _ in ops)


@pytest.mark.parametrize(
    "mode,scale",
    [
        ("Direct", 1),
        ("Cartesian", 1),
        ("Cartesian_au", 10),
        ("Cartesian_angstrom", 10 * 0.529177210903),
    ],
)
def test_same_site_mapping_in_stru_coordinate_units(tmp_path, mode, scale):
    from zstar.shared_response import read_structure
    from zstar.structure_io import read_abacus_stru, wyckoff_summary
    from zstar.symmetry_reduction import reduce_abacus_atoms

    path = tmp_path / "STRU"
    path.write_text(
        "ATOMIC_SPECIES\nSi 28 Si.upf\n\nLATTICE_CONSTANT\n10\n\n"
        "LATTICE_VECTORS\n1 0 0\n0 1 0\n0 0 1\n\n"
        f"ATOMIC_POSITIONS\n{mode}\nSi\n0\n2\n0 0 0 1 1 1\n"
        + " ".join([str(scale / 2)] * 3)
        + " 1 1 1\n",
        encoding="utf-8",
    )
    shared = read_structure(path)
    parsed = read_abacus_stru(path)
    np.testing.assert_allclose(shared.scaled_positions, parsed.positions_fractional, atol=1e-9)
    assert wyckoff_summary(path)["number"] == 229
    assert reduce_abacus_atoms(path).representatives == (1,)
    assert len(make_phonopy(shared).symmetry.get_independent_atoms()) == 1


@pytest.mark.parametrize("calc,unit", [("abacus", 0.529177210903), ("vasp", 1)])
@pytest.mark.parametrize("tol", [DEFAULT_SYMPREC, 0.0007])
def test_phonopy_native_units_round_trip(tmp_path, calc, unit, tol):
    from zstar.phonon_post import get_phonopy_params
    from zstar.symmetry_policy import phonopy_symprec

    raw = phonopy_symprec(tol, calc)
    assert raw * unit == pytest.approx(tol, abs=1e-14)
    yaml_file = tmp_path / "phonopy_disp.yaml"
    yaml_file.write_text(
        f"phonopy:\n  calculator: {calc}\n  symmetry_tolerance: {raw}\n"
        "  configuration:\n    dim: '1 1 1'\n"
    )
    assert get_phonopy_params(yaml_file)[1] == pytest.approx(tol, abs=1e-14)


@pytest.mark.parametrize("family", ["bec", "phonon"])
@pytest.mark.parametrize("user_tol", [None, 0.0008])
def test_cli_post_reuses_preparation_tolerance(tmp_path, family, user_tol):
    from zstar.cli_frontend import handle_canonical_cli
    from zstar.project_manifest import read_manifest

    calls = []
    args = [family, "pre", "--root", str(tmp_path), "--calculator", "abacus"]
    if user_tol is not None:
        args += [f"--tol={user_tol}"]
    handle_canonical_cli(args, calls.append)
    expected = user_tol or DEFAULT_SYMPREC
    assert read_manifest(family, tmp_path)["options"]["symprec_A"] == expected
    handle_canonical_cli([family, "post", "--root", str(tmp_path)], calls.append)
    last = calls[-1]
    assert float(last[last.index("--symmprec") + 1]) == expected
    handle_canonical_cli([family, "post", "--root", str(tmp_path), "--tol", "0.0006"], calls.append)
    assert "--symmprec" not in calls[-1]


def test_stale_displacements_are_not_scheduled(tmp_path):
    from zstar.phonon_workflow import generate_phonon_script

    (tmp_path / "phonopy_disp.yaml").write_text("displacements:\n- atom: 1\n")
    for i in (1, 84):
        folder = tmp_path / f"disp-{i:03d}"
        folder.mkdir()
        (folder / "STRU").touch()
    with pytest.raises(ValueError, match="expects 1 displacements"):
        generate_phonon_script(tmp_path, backend="slurm")
    assert not list(tmp_path.glob("*.slurm"))


@pytest.mark.skipif(not os.environ.get("ZSTAR_MP22961_STRU"), reason="external cluster fixture")
def test_original_mp22961_without_geometry_refinement(tmp_path, monkeypatch):
    from zstar.deal_polar import get_star_atom
    from zstar.shared_response import read_structure
    from zstar.structure_io import wyckoff_summary
    from zstar.symmetry_reduction import reduce_abacus_atoms
    from zstar.response.structure import StructureSpec, analyze_space_group

    source = Path(os.environ["ZSTAR_MP22961_STRU"]).resolve()
    atoms = read_structure(source)
    initial = atoms.positions.copy()
    ops, count = _plan(atoms)
    assert (len(ops), count) == (48, 4)
    assert wyckoff_summary(source)["number"] == 227
    reduced = reduce_abacus_atoms(source)
    monkeypatch.chdir(tmp_path)
    indices, labels, masses = get_star_atom(source.resolve())
    assert tuple(indices) == reduced.representatives
    assert labels == [atoms.symbols[i - 1] for i in indices]
    np.testing.assert_allclose(masses, atoms.masses[np.array(indices) - 1])
    spec = StructureSpec(atoms.cell, atoms.scaled_positions, tuple(atoms.symbols))
    report = analyze_space_group(spec)
    assert report.status == "stable" and report.operation_count == 48
    assert reduced.space_group == report.space_group == "Fd-3m"
    assert reduced.equivalent_atoms == report.equivalent_atoms
    for rotation, perm in ops:
        assert any(
            np.array_equal(perm, op.permutation)
            and np.allclose(rotation, op.rotation_cartesian, atol=1e-12, rtol=0)
            for op in report.operations
        )
    np.testing.assert_array_equal(atoms.positions, initial)
    # An explicit historical control in memory only, never scheduled.
    control = make_phonopy(atoms, symprec=1e-6)
    control.generate_displacements(distance=0.01, is_plusminus="auto")
    assert len(control.displacements) == 84


@pytest.mark.skipif(not os.environ.get("ZSTAR_MP22961_STRU"), reason="external cluster fixture")
def test_mp22961_symmetry_breaking_is_not_projected_away():
    from zstar.shared_response import read_structure
    from zstar.response.structure import StructureSpec, analyze_space_group

    atoms = read_structure(os.environ["ZSTAR_MP22961_STRU"])
    parent = make_phonopy(atoms).symmetry.symmetry_operations
    xyz = atoms.positions.copy()
    xyz[0] += [0.011, 0.006, 0.003]
    atoms.positions = xyz
    ops, count = _plan(atoms)
    # This direction is close to one mirror. Independently check how many
    # parent operations still respect the perturbed sites at the physical tolerance.
    valid = []
    pos = atoms.scaled_positions
    for w, t in zip(parent["rotations"], parent["translations"]):
        delta = (pos @ w.T + t)[:, None, :] - pos[None, :, :]
        distances = np.linalg.norm((delta - np.rint(delta)) @ atoms.cell, axis=2)
        distances[atoms.numbers[:, None] != atoms.numbers[None, :]] = np.inf
        if np.max(distances.min(axis=1)) <= DEFAULT_SYMPREC:
            valid.append((w, distances.argmin(axis=1)))
    assert len(valid) == len(ops) == 2 and count == 50
    assert sorted(round(np.linalg.det(r)) for r, _ in ops) == [-1, 1]
    assert all(any(np.array_equal(p, q) for _, q in valid) for _, p in ops)
    report = analyze_space_group(
        StructureSpec(atoms.cell, atoms.scaled_positions, tuple(atoms.symbols))
    )
    assert report.space_group == "Cm"
    assert report.operation_count == 2 and len(report.representatives) == 11
    np.testing.assert_allclose(atoms.positions, xyz, atol=1e-12, rtol=0)


def test_abacus_bohr_and_angstrom_tolerances_give_same_group():
    import spglib
    from zstar.symmetry_policy import BOHR_ANGSTROM, phonopy_symprec

    # 0.0008 A separates the two cutoffs that would arise from passing the
    # same bare number for Angstrom and Bohr.
    cell = np.diag([4.0, 4.0008, 4.0])
    sites = ([[0, 0, 0]], [1])
    direct = spglib.get_symmetry_dataset((cell, *sites), symprec=DEFAULT_SYMPREC)
    bohr = (cell / BOHR_ANGSTROM, *sites)
    corrected = spglib.get_symmetry_dataset(
        bohr, symprec=phonopy_symprec(DEFAULT_SYMPREC, "abacus")
    )
    unconverted = spglib.get_symmetry_dataset(bohr, symprec=DEFAULT_SYMPREC)
    assert direct.number == corrected.number == 221
    assert unconverted.number != direct.number


def test_missing_inequivalent_born_response_cannot_be_filled_with_zero(tmp_path, monkeypatch):
    from zstar.verify_born_symmetry import run_symcheck

    monkeypatch.chdir(tmp_path)
    (tmp_path / "STRU").write_text(
        "LATTICE_CONSTANT\n10\nLATTICE_VECTORS\n1 0 0\n0 1 0\n0 0 1\n"
        "ATOMIC_POSITIONS\nDirect\nNa\n0\n1\n0 0 0\nCl\n0\n1\n0.5 0.5 0.5\n"
    )
    (tmp_path / "BEC.rep.raw.dat").write_text("* 1 Na 1 0 0 0 1 0 0 0 1\n")
    with pytest.raises(ValueError, match="Missing Born response for atom 2"):
        run_symcheck(all=None)
    assert not (tmp_path / "BEC.dat").exists()


def test_pre_submission_reports_count_before_scheduler(tmp_path, monkeypatch, capsys):
    from zstar.cli import zstar_cli
    from zstar import workflow

    (tmp_path / "0.no-move").mkdir()
    for suffix in ("x", "y", "z"):
        (tmp_path / "1.Si" / suffix).mkdir(parents=True)

    seen = []

    def fake_submit(script, backend):
        seen.append(capsys.readouterr().out)
        return "scheduler stub"

    monkeypatch.setattr(workflow, "submit_backend_script", fake_submit)
    zstar_cli(["bec", "job", "--root", str(tmp_path), "--system", "slurm", "--submit"])
    assert len(seen) == 1
    assert "Expected displacements: 3 | reference structures: 1 | total structures: 4" in seen[0]


def test_unprepared_submission_never_calls_scheduler(tmp_path, monkeypatch):
    from zstar.cli import zstar_cli
    from zstar import workflow

    monkeypatch.setattr(
        workflow, "submit_backend_script", lambda *args: pytest.fail("unexpected submission")
    )
    with pytest.raises(SystemExit, match="displacement count"):
        zstar_cli(["bec", "job", "--root", str(tmp_path), "--system", "slurm", "--submit"])


@pytest.mark.parametrize("source", ["default", "yaml", "metadata"])
def test_spectrum_uses_native_preparation_threshold(tmp_path, monkeypatch, source):
    import phonopy
    from zstar.phonon_spectrum import _load_phonon
    from zstar.symmetry_policy import BOHR_ANGSTROM

    data = "phonopy:\n  calculator: abacus\n"
    expected = DEFAULT_SYMPREC
    if source == "yaml":
        expected = 0.00083
        data += f"  symmetry_tolerance: {expected / BOHR_ANGSTROM}\n"
    elif source == "metadata":
        expected = 0.00079
        (tmp_path / "phonon_spectrum.json").write_text(json.dumps({"symmetry_tolerance": expected}))
    (tmp_path / "phonopy.yaml").write_text(data + "force_constants: []\n")

    def read_archive(*, symprec, **kwargs):
        return symprec

    monkeypatch.setattr(phonopy, "load", read_archive)
    native = _load_phonon(tmp_path, nac=False, born=None, calculator="abacus")
    assert native * BOHR_ANGSTROM == pytest.approx(expected, abs=1e-14)


def test_archive_analysis_uses_the_same_group_representation():
    from tools.shared_response.analyze_archive import operations

    geom = {
        "cell_A": np.diag([4.0, 4.0008, 4.0]),
        "fractional_positions": [[0.0, 0.0, 0.0]],
        "symbols": ["Si"],
    }
    ops, info = operations(geom, 3)
    assert info["symprec_A"] == DEFAULT_SYMPREC
    assert info["number"] == 221 and len(ops) == 48
    for rotation, _ in ops:
        np.testing.assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-12)


def test_vasp_mode_job_reports_the_prepared_count(tmp_path, capsys):
    from zstar.spectroscopy_backends import generate_calculator_spectra_script

    manifest = {
        "calculator": "vasp",
        "stages": [
            {"name": "reference", "reference": True},
            {"name": "mode-0004/plus"},
            {"name": "mode-0004/minus"},
        ],
    }
    (tmp_path / "spectra_manifest.json").write_text(json.dumps(manifest))
    generate_calculator_spectra_script(tmp_path, backend="slurm", calculator_command="vasp_std")
    assert "Expected displacements: 2 | reference structures: 1" in capsys.readouterr().out


def test_same_order_does_not_mean_same_symmetry_and_reordering_is_harmless(tmp_path):
    from types import SimpleNamespace
    from zstar.shared_response import operation_fingerprint

    def tetragonal(sides):
        return make_phonopy(
            PhonopyAtoms(symbols=["Si"], cell=np.diag(sides), scaled_positions=[[0, 0, 0]])
        )

    original = tetragonal([4, 4, 5])
    changed = tetragonal([5, 4, 4])
    ops = symmetry_operations(original)
    assert len(ops) == len(symmetry_operations(changed)) == 16
    fingerprint = operation_fingerprint(original, ops)
    order = original.symmetry.symmetry_operations["rotations"][::-1]
    reordered = SimpleNamespace(symmetry=SimpleNamespace(symmetry_operations={"rotations": order}))
    assert operation_fingerprint(reordered, ops[::-1]) == fingerprint
    path = tmp_path / "symmetry.json"
    with pytest.raises(ValueError, match="differ from the prepared ensemble"):
        symmetry_operations(changed, expected_fingerprint=fingerprint, diagnostics_path=path)
    assert json.loads(path.read_text())["status"] == "FAIL"


def test_standalone_force_collection_follows_plan_and_input_suffix(tmp_path, monkeypatch):
    from zstar.phonon_post import _displacement_forces

    monkeypatch.chdir(tmp_path)
    (tmp_path / "phonopy_disp.yaml").write_text("displacements:\n" + "- atom: 1\n" * 10)
    for i in range(1, 11):
        stage = tmp_path / f"disp-{i}"
        for output in ("OUT.OLD", "OUT.ACTIVE"):
            (stage / output).mkdir(parents=True)
            (stage / output / "running_scf.log").touch()
        (stage / "INPUT").write_text("INPUT_PARAMETERS\nsuffix ACTIVE\n")
    paths = _displacement_forces("abacus")
    assert [p.parent.parent.name for p in paths] == [f"disp-{i}" for i in range(1, 11)]
    assert all(p.parent.name == "OUT.ACTIVE" for p in paths)
    (tmp_path / "disp-84").mkdir()
    with pytest.raises(ValueError, match="inconsistent indices"):
        _displacement_forces("abacus")


def test_spectrum_round_trip_reuses_calculator_and_tolerance(tmp_path, monkeypatch):
    from zstar.cli_frontend import handle_canonical_cli
    from zstar.project_manifest import read_manifest

    (tmp_path / "POSCAR").write_text("Si\n1.0\n4 0 0\n0 4 0\n0 0 4\nSi\n1\nDirect\n0 0 0\n")
    monkeypatch.setattr("zstar.phonon_gen.run_phonopy_and_process_files", lambda **k: ["disp-001"])
    calls = []
    args = [
        "phonon",
        "pre",
        "--spectrum",
        "--root",
        str(tmp_path),
        "--stru",
        "POSCAR",
        "--calculator",
        "vasp",
        "--tol",
        "0.0008",
    ]
    handle_canonical_cli(args, calls.append)
    record = read_manifest("phonon", tmp_path)
    assert record["calculator"] == "vasp"
    assert record["options"]["symprec_A"] == 0.0008
    handle_canonical_cli(["phonon", "post", "--root", str(tmp_path)], calls.append)
    assert calls[0][calls[0].index("--stru") + 1] == "POSCAR"
    assert calls[0][calls[0].index("--symmprec") + 1] == "0.0008"

    def fake_spectrum(root, **kwargs):
        assert kwargs["calculator"] == "vasp"
        return {"outputs": []}

    monkeypatch.setattr("zstar.phonon_spectrum.run_phonon_spectrum", fake_spectrum)
    handle_canonical_cli(["phonon", "spectrum", "--root", str(tmp_path)], calls.append)


def test_canonical_spectra_job_reports_shared_count(tmp_path, capsys):
    from zstar.shared_abacus import prepare_shared_abacus
    from zstar.spectra_frontend import run_spectra_cli
    from tests.test_shared_response import make_stru

    make_stru(tmp_path / "STRU")
    response = tmp_path / "bec"
    metadata = prepare_shared_abacus(tmp_path / "STRU", root=response)
    args = ["--root", str(tmp_path / "spectra")]
    run_spectra_cli(["pre", "--response", str(response), *args], pytest.fail)
    capsys.readouterr()
    run_spectra_cli(["job", "--system", "slurm", *args], pytest.fail)
    plan = capsys.readouterr().out
    assert f"Expected displacements: {len(metadata['stages'])} | reference structures: 1" in plan
    assert "reusing the BEC ensemble" in plan


@pytest.mark.parametrize("version", ["2.36.0", "4.4.0"])
@pytest.mark.parametrize("calculator", ["abacus", "vasp"])
@pytest.mark.parametrize("nac", [False, True])
def test_phonopy_cli_generation_and_force_collection(
    tmp_path, monkeypatch, version, calculator, nac
):
    from types import SimpleNamespace
    from zstar import phonon_gen, phonon_post
    from zstar.symmetry_policy import phonopy_symprec

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("zstar.phonopy_stru.version", lambda package: version)
    calls = []

    def capture(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def normalize(source, destination, **kwargs):
        destination.write_bytes(source.read_bytes())

    monkeypatch.setattr(phonon_gen.subprocess, "run", capture)
    for module in (phonon_gen, phonon_post):
        monkeypatch.setattr(module, "write_phonopy_compatible_stru", normalize)
    abacus = calculator == "abacus"
    source = Path("STRU" if abacus else "POSCAR")
    source.write_text("ATOMIC_SPECIES" if abacus else "Si")
    phonon_gen._phonopy_displacements(
        source, dim="1 1 1", symm_tol=DEFAULT_SYMPREC, calculator=calculator
    )
    Path("phonopy_disp.yaml").write_text(
        "phonopy:\n  configuration:\n    dim: '1 1 1'\ndisplacements:\n- atom: 1\n"
    )
    log = Path("disp-001") / ("OUT.X/running_scf.log" if abacus else "vasprun.xml")
    log.parent.mkdir(parents=True)
    log.write_text("forces")
    Path("BORN").write_text("also present when NAC is off")
    phonon_post.run_eigen_irrep(
        f_stru=str(source), nac=nac, q_direction=(1.0, 0.0, 0.0) if nac else None
    )
    generate, collect, qpoints, irreps = calls
    split = version.startswith("4")
    assert generate[0] == collect[0] == ("phonopy-init" if split else "phonopy")
    assert ("--pa=P" in generate) == split
    assert "-f" in collect and str(log) in collect
    for command in calls:
        tolerance = next(x for x in command if x.startswith("--tolerance="))
        assert float(tolerance.split("=")[1]) == pytest.approx(
            phonopy_symprec(DEFAULT_SYMPREC, calculator)
        )
    for command in (qpoints, irreps):
        assert command[0] == "phonopy"
        assert ("--nac" in command) == (nac and not split)
        assert ("--nonac" in command) == (split and not nac)
        assert ("--q-direction" in command) == nac
        if split:
            assert "phonopy_disp.yaml" in command
            assert "-c" not in command and "--dim=1 1 1" not in command
            assert "--noreadfc" in command and "--no-fc-symmetry" in command
            assert "--fc-calc=traditional" in command
        else:
            assert f"--{calculator}" in command and "-c" in command
    assert ("--pa=P" in qpoints) == split
    assert "--pa=auto" in irreps


@pytest.mark.parametrize("version", ["2.36.0", "2.37.1", "2.38.1"])
def test_legacy_phonopy_abacus_rounding_never_changes_the_displacement(tmp_path, version):
    from zstar.phonopy_stru import restore_abacus_precision

    lattice = np.array([[6.123456423, 0, 0], [0.307629738, 5.0, 0.0], [0, 0, 5.0]])
    sites = np.array([[0.2, 0.3, 0.5], [0.02, 0, 0.0]])
    step = np.array([0.0018561, -0.01209, 0.00137])
    expected = sites.copy()
    expected[1] += step @ np.linalg.inv(lattice)
    plan = dict(
        phonopy=dict(version=version, calculator="abacus"),
        physical_unit=dict(length="au"),
        supercell=dict(
            lattice=lattice.tolist(),
            points=[dict(symbol=s, coordinates=p) for s, p in zip(["Si", "C"], sites.tolist())],
        ),
        displacements=[dict(atom=2, displacement=step.tolist())],
    )

    def old(row):
        return " ".join(f"{x:0<12f}" for x in row)

    path = tmp_path / "STRU-001"
    rounded = (
        "ATOMIC_SPECIES\nSi 28 Si.upf\nC 12 C.upf\n\nLATTICE_CONSTANT\n1.0\n\nLATTICE_VECTORS\n"
        + "\n".join(old(row) for row in lattice)
        + "\n\nATOMIC_POSITIONS\nDirect\n\nSi\n0\n1\n"
        + old(expected[0])
        + " 1 1 1 mag 0\n\nC\n0\n1\n"
        + old(expected[1])
        + " 1 1 1 mag 1.5\n"
    )
    path.write_text(rounded)
    restore_abacus_precision([path], plan)
    output = path.read_text().splitlines()
    assert "C 12 C.upf" in output and output[-1].endswith("1 1 1 mag 1.5")
    index = output.index("LATTICE_VECTORS") + 1
    written = np.array([x.split() for x in output[index : index + 3]], dtype=float)
    np.testing.assert_allclose(written, lattice, atol=1e-14, rtol=0)
    actual = np.array(output[-1].split()[:3], dtype=float)
    np.testing.assert_allclose((actual - sites[1]) @ written, step, rtol=0, atol=1e-14)
    bad = rounded.replace(old(expected[1]), "0.01 0 0")
    path.write_text(bad)
    with pytest.raises(ValueError, match="beyond rounding"):
        restore_abacus_precision([path], plan)
    assert path.read_text() == bad
    path.write_text(rounded.replace("C\n0\n1\n", "O\n0\n1\n"))
    with pytest.raises(ValueError, match="atom order"):
        restore_abacus_precision([path], plan)
    for clean_version in ("2.38.2", "4.4.0"):
        plan["phonopy"]["version"] = clean_version
        path.write_text("preserved verbatim")
        restore_abacus_precision([path], plan)
        assert path.read_text() == "preserved verbatim"
