import os
from pathlib import Path

import numpy as np
import pytest

from zstar.abacus_compat import (
    MODERN,
    adapt_pyatb_input,
    final_structure,
    matrix_input,
    pyatb_matrices,
    pyatb_source,
)
from zstar.insulation import parse_abacus_occupation_gap
from zstar.molecular_position import read_r0_position_matrices, read_r0_sparse_matrix
from zstar.workflow import scf_is_complete, reuse_reference_charge


def _mesh(occ=2):
    return (
        "# Ionic_Step 1\n"
        "spin=1 k-point=1/2 Cartesian=0 0 0 (40 plane wave)\n"
        "1 -1 2\n2 2 0\n"
        "spin=1 k-point=2/2 Cartesian=0 .5 0 (50 plane wave)\n"
        f"1 0 {occ}\n2 3 0\n"
    )


def test_develop_occupation_and_charge(tmp_path):
    output = tmp_path / "OUT.ABACUS"
    output.mkdir()
    (output / "running_scf.log").write_text("#SCF IS CONVERGED#\nTotal  Time  : 1 s")
    assert scf_is_complete(tmp_path)
    path = output / "eig_occ.txt"
    path.write_text(_mesh() + _mesh().replace("Step 1", "Step 2"))
    gap = parse_abacus_occupation_gap(path)
    assert gap["insulating"] and gap["kpoint_count"] == 2 and gap["gap_eV"] == 2
    path.write_text(_mesh().partition("spin=1 k-point=2")[0])
    assert parse_abacus_occupation_gap(path) is None
    path.write_text(_mesh().replace("2 3 0", "2 3 0.12"))
    assert not parse_abacus_occupation_gap(path)["insulating"]
    (output / "chg.cube").write_text("density")
    (output / "chg_ini.cube").write_text("initial")
    (output / "potes.cube").write_text("potential")
    target = tmp_path / "stage"
    target.mkdir()
    (target / "INPUT").write_text("INPUT_PARAMETERS\nsuffix ABACUS\n")
    assert [p.name for p in reuse_reference_charge(tmp_path, target)] == ["chg.cube"]


def test_input_does_not_mix_conflicting_matrix_parameters():
    data = matrix_input("INPUT_PARAMETERS\nout_hsr 3\nout_mat_hs2 0\nout_mat_r 0\n")
    fields = [s.split() for s in data.splitlines() if s.strip().startswith("out_")]
    assert fields == [["out_mat_hs2", "1"], ["out_mat_r", "1"]]


def _write_matrix(path, val, r="0 0 0"):
    path.write_text(
        f"""Ionic_Step 1 # ABACUS
 # print matrix
 1 # number of spin directions
 1 # spin index
 2 # number of localized basis
 1 # number of Bravais lattice vector R
user_defined_lattice
1
 # CSR Format
{r} 2
 # CSR values
 {val}
 2.5
 # CSR column indices
 0 1
 # CSR row pointers
 0 1 2
"""
    )


def test_develop_matrix_translation_preserves_blocks_and_originals(tmp_path):
    output = tmp_path / "OUT.ABACUS"
    output.mkdir()
    for i, name in enumerate(MODERN):
        _write_matrix(output / name, i + 1)
    input_path = tmp_path / "Input"
    input_path.write_text("HR_route old\nSR_route old\nrR_route old\n")
    adapt_pyatb_input(output, input_path)
    h, s, r = [Path(line.split()[1]) for line in input_path.read_text().splitlines()]
    assert h.parent != output
    np.testing.assert_allclose(read_r0_sparse_matrix(h), np.diag([1, 2.5]))
    np.testing.assert_allclose(read_r0_sparse_matrix(s), np.diag([2, 2.5]))
    np.testing.assert_allclose(read_r0_position_matrices(r)[:, 0, 0], [3, 4, 5])
    assert set(p.name for p in output.iterdir()) == set(MODERN)
    original = (output / MODERN[-1]).stat()
    _write_matrix(output / MODERN[-1], 5, "0 1 0")
    os.utime(output / MODERN[-1], ns=(original.st_atime_ns, original.st_mtime_ns))
    with pytest.raises(ValueError, match="Inconsistent lattice vectors"):
        pyatb_matrices(output)
    assert read_r0_position_matrices(r)[2, 0, 0] == 5


def test_matrix_cache_checks_content_and_reuses_intact_views(tmp_path, monkeypatch):
    from zstar import abacus_compat

    output = tmp_path / "OUT.ABACUS"
    output.mkdir()
    for i, name in enumerate(MODERN):
        _write_matrix(output / name, i + 1)
    targets = pyatb_matrices(output)
    h = targets[0]
    native = output / MODERN[0]
    old = native.stat()
    _write_matrix(native, 7)
    assert native.stat().st_size == old.st_size
    os.utime(native, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert pyatb_matrices(output) == targets
    assert read_r0_sparse_matrix(h)[0, 0] == 7

    old = h.stat()
    correct = h.read_bytes()
    corrupt = correct.replace(b"7 2.5", b"8 2.5")
    assert corrupt != correct and len(corrupt) == len(correct)
    h.write_bytes(corrupt)
    os.utime(h, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert pyatb_matrices(output) == targets
    assert h.read_bytes() == correct

    def unexpected_conversion(*args):
        pytest.fail("intact CSR cache was converted twice")

    monkeypatch.setattr(abacus_compat, "_write_legacy_matrices", unexpected_conversion)
    assert pyatb_matrices(output) == targets


def test_pyatb_input_view_only_for_develop(tmp_path):
    output = tmp_path / "OUT.ABACUS"
    output.mkdir()
    assert pyatb_source(tmp_path) == tmp_path
    (tmp_path / "INPUT").write_text("INPUT_PARAMETERS\nsuffix ABACUS\n")
    (tmp_path / "STRU").write_text("original")
    (output / "INPUT.info").write_text("latname user_defined_lattice\nnspin 1\n")
    (output / "eig_occ.txt").write_text(_mesh())
    log = output / "running_scf.log"
    original = "Autoset the number of electrons = 2\nNBANDS = 2\n#FERMI ENERGY# 1.2 eV\n!FINAL_ETOT_IS -3 eV\n"
    log.write_text(original)
    view = pyatb_source(tmp_path)
    assert "EFERMI = 1.2" in (view / output.name / log.name).read_text()
    assert log.read_text() == original
    assert not (output / "INPUT").exists()
    (output / "STRU_FINAL").write_text("final")
    assert final_structure(tmp_path) == output / "STRU_FINAL"
    (output / "STRU_ION_D").touch()
    with pytest.raises(ValueError, match="at most one"):
        final_structure(tmp_path)


def test_develop_sparse_support_aligns_h_s_r_and_rejects_truncation(tmp_path):
    output = tmp_path / "OUT.ABACUS"
    output.mkdir()
    for i, name in enumerate(MODERN):
        _write_matrix(output / name, i + 1, "0 0 0" if i == 0 else "0 1 0")
    h, s, r = pyatb_matrices(output)
    for p in (h, s, r):
        assert p.read_text().splitlines()[2].split()[-1] == "2"
    assert h.read_text().endswith("0 1 0 0\n")
    assert s.read_text().splitlines()[3] == "0 0 0 0"
    assert r.read_text().splitlines()[3:8] == ["0 0 0", "0", "0", "0", "0 1 0"]
    original = h.read_bytes()
    path = output / MODERN[0]
    path.write_text(path.read_text().rsplit(" ", 1)[0])
    with pytest.raises(ValueError, match="Truncated CSR"):
        pyatb_matrices(output)
    assert h.read_bytes() == original


def test_pyatb_missing_valences_use_species_order_from_upfs(tmp_path):
    output = tmp_path / "OUT.POLAR"
    output.mkdir()
    for i, name in enumerate(MODERN):
        _write_matrix(output / name, i + 1)
    (tmp_path / "STRU").write_text(
        "ATOMIC_SPECIES\nSi 28 Si.upf\nO 16 O.upf\nLATTICE_CONSTANT\n10\n"
    )
    (tmp_path / "Si.upf").write_text('<PP_HEADER z_valence="4.0"/>')
    (tmp_path / "O.upf").write_text('<PP_HEADER z_valence="6.0"/>')
    path = tmp_path / "Input"
    path.write_text("HR_route old\nSR_route old\nrR_route old\nvalence_e   # set valences\n")
    adapt_pyatb_input(output, path)
    assert "valence_e 4 6\n" in path.read_text()
    initial = path.read_bytes()
    adapt_pyatb_input(output, path)
    assert initial == path.read_bytes()


@pytest.mark.parametrize("name", ["ElecStaticPot.cube", "potes.cube", "pot_es.cube"])
def test_recognize_legacy_and_develop_potential_cubes(tmp_path, monkeypatch, name):
    from zstar.potential import resolve_cube_path
    from zstar.polarization_2d import find_charge_cube

    monkeypatch.chdir(tmp_path)
    out = tmp_path / "OUT.TEST"
    out.mkdir()
    (out / name).write_text("potential")
    (out / "chg_ini.cube").write_text("initial")
    (out / "chg.cube").write_text("converged")
    assert resolve_cube_path(None) == out / name
    assert find_charge_cube(tmp_path) == out / "chg.cube"


def test_legacy_relaxation_view_keeps_single_log(tmp_path):
    from zstar.response.abacus_strain import _single_log

    output = tmp_path / "OUT.TEST"
    output.mkdir()
    for dest in (tmp_path / "INPUT", output / "INPUT", tmp_path / "STRU"):
        dest.write_text("fixture")
    log = output / "running_relax.log"
    log.write_text("ionic relaxation fixture")
    view = pyatb_source(tmp_path)
    assert (view / output.name / "running_scf.log").read_bytes() == log.read_bytes()
    assert _single_log(tmp_path) == log
    assert not (output / "running_scf.log").exists()


def test_mixed_abacus_outputs_fail_before_reusing_results(tmp_path):
    from zstar.abacus_compat import LEGACY, occupation_file

    (tmp_path / "eig_occ.txt").touch()
    (tmp_path / "istate.info").touch()
    with pytest.raises(ValueError, match="Mixed ABACUS occupation"):
        occupation_file(tmp_path)
    (tmp_path / MODERN[0]).touch()
    (tmp_path / LEGACY[0]).touch()
    with pytest.raises(ValueError, match="Mixed LTS and develop matrix"):
        pyatb_matrices(tmp_path)


def test_charge_reuse_and_potential_follow_selected_suffix(tmp_path, monkeypatch):
    from zstar.polarization_2d import find_charge_cube
    from zstar.potential import resolve_cube_path

    monkeypatch.chdir(tmp_path)
    for suffix, cube, pot in (
        ("OLD", "SPIN1_CHG.cube", "ElecStaticPot.cube"),
        ("NEW", "chg.cube", "potes.cube"),
    ):
        output = tmp_path / f"OUT.{suffix}"
        output.mkdir()
        (output / cube).write_text(suffix)
        (output / pot).write_text(suffix)
    target = tmp_path / "stage"
    with pytest.raises(ValueError, match="Ambiguous ABACUS output"):
        reuse_reference_charge(tmp_path, target)
    assert not target.exists()
    (tmp_path / "INPUT").write_text("INPUT_PARAMETERS\nsuffix NEW\n")
    assert find_charge_cube(tmp_path).read_text() == "NEW"
    assert resolve_cube_path(None).read_text() == "NEW"
    copied = reuse_reference_charge(tmp_path, target)
    assert len(copied) == 1 and copied[0].read_text() == "NEW"
    (tmp_path / "OUT.NEW" / "SPIN1_CHG.cube").write_text("old")
    with pytest.raises(ValueError, match="Mixed LTS and develop charge"):
        reuse_reference_charge(tmp_path, target)
    with pytest.raises(ValueError, match="Mixed LTS and develop charge"):
        find_charge_cube(tmp_path)


def test_initial_density_is_not_reused_or_integrated(tmp_path):
    from zstar.polarization_2d import find_charge_cube

    out = tmp_path / "OUT.POLAR"
    out.mkdir()
    for name in ("chg_ini.cube", "chgs1_ini.cube", "potes.cube"):
        (out / name).write_text("initial")
    with pytest.raises(FileNotFoundError):
        reuse_reference_charge(tmp_path, tmp_path / "stage")
    with pytest.raises(FileNotFoundError):
        find_charge_cube(out)


def test_preserve_develop_text_precision_when_using_lts_parameter_spelling():
    text = matrix_input("INPUT_PARAMETERS\nout_hsr 1 12\nout_mat_r 1 14\n")
    assert [x.split() for x in text.splitlines() if x.startswith("out_")] == [
        ["out_mat_hs2", "1", "12"],
        ["out_mat_r", "1", "14"],
    ]


def test_template_precision_survives_bec_and_strain_preparation(tmp_path, monkeypatch):
    from zstar.gen_polar import gen_input_in_folder
    from zstar.workflow import _prepare_abacus_input
    from zstar.response.strain import _set_matrix_output

    monkeypatch.chdir(tmp_path)
    source = tmp_path / "template"
    raw = "INPUT_PARAMETERS\nout_hsr 1 12\nout_mat_hs2 0\nout_mat_r 1 14\n"
    source.write_text(raw)
    gen_input_in_folder(0.1, nscf_calculator="pyatb", input_mode="pyatb", scf_input=source)
    _prepare_abacus_input(tmp_path, reference=True)
    strain = tmp_path / "strain"
    strain.write_text(raw)
    _set_matrix_output(strain, enabled=True)
    for path in (tmp_path / "INPUT-scf", tmp_path / "INPUT", strain):
        fields = [line.split() for line in path.read_text().splitlines()]
        assert [
            row for row in fields if row and row[0] in ("out_mat_hs2", "out_hsr", "out_mat_r")
        ] == [
            ["out_mat_hs2", "1", "12"],
            ["out_mat_r", "1", "14"],
        ]
    _set_matrix_output(strain, enabled=False)
    fields = [x.split() for x in strain.read_text().splitlines() if x.startswith("out_")]
    assert fields == [["out_mat_hs2", "0"], ["out_mat_r", "0"]]
    assert source.read_text() == raw
