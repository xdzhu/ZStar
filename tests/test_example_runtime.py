"""The example shell launchers must not shadow the user's configuration."""

import importlib.util
from pathlib import Path


def test_example_shell_helpers_do_not_require_execute_permissions():
    root = Path(__file__).parents[1]/'examples'
    for path in root.rglob('*.sh'):
        if {'results', 'legacy', 'work'}.intersection(path.relative_to(root).parts):
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.lstrip()
            assert not line.startswith('export PYTHONPATH='), path
            if '.sh"' in line:
                assert not line.startswith(('exec "', '"')), (path, line)


def test_unified_spectroscopy_inputs_match_reference_geometry():
    import numpy as np
    from zstar.shared_response import read_structure
    root = Path(__file__).parents[1]/'examples/IR_Raman_Spectra'
    for case in ('Bulk_HfO2', '2D_MoS2', 'Nanowire_Sb2S3', 'Molecule_CH4'):
        actual = read_structure(root/case/'run/STRU')
        expected = read_structure(root/case/'results/Unified/inputs/STRU')
        assert actual.symbols == expected.symbols
        np.testing.assert_allclose(actual.cell, expected.cell, atol=1e-8)
        np.testing.assert_allclose(actual.positions, expected.positions, atol=1e-8)


def test_example_runtime_config_and_environment(tmp_path, monkeypatch):
    source = Path(__file__).parents[1] / "examples/common/runtime.py"
    spec = importlib.util.spec_from_file_location("example_runtime", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("ZSTAR_CONFIG", str(tmp_path / "missing.toml"))
    for key in ("ABACUS_COMMAND", "PYATB_COMMAND", "OMP_NUM_THREADS",
                "ZSTAR_ABACUS_EXECUTABLE", "ZSTAR_PYATB_EXECUTABLE"):
        monkeypatch.delenv(key, raising=False)
    config = tmp_path / ".zstar/config.toml"
    config.parent.mkdir()
    config.write_text('[executables]\nabacus="/opt/abacus"\npyatb="/opt/pyatb"\n'
                      '[execution]\nmpi=4\nomp=3\n')
    assert module.commands(tmp_path) == (
        "mpirun -np 4 /opt/abacus", "mpirun -np 4 /opt/pyatb", "3")
    monkeypatch.setenv("ABACUS_COMMAND", "custom-launch abacus")
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    assert module.commands(tmp_path) == (
        "custom-launch abacus", "mpirun -np 4 /opt/pyatb", "2")


def test_release_audit_keeps_the_virtualenv_executable(tmp_path, monkeypatch):
    import json
    import os
    from types import SimpleNamespace

    import pytest

    from tools import release_example_audit as audit

    base = tmp_path / "base" / "python"
    base.parent.mkdir()
    base.touch()
    virtual = tmp_path / "env" / "bin" / "python"
    virtual.parent.mkdir(parents=True)
    try:
        virtual.symlink_to(base)
    except OSError:
        pytest.skip("A symlink is needed to represent this virtual environment")
    (tmp_path / "examples" / "case").mkdir(parents=True)
    (tmp_path / "examples" / "manifest.json").write_text(
        json.dumps({"cases": [{"path": "case"}]}), encoding="utf-8"
    )
    monkeypatch.setattr(audit.sys, "executable", str(virtual))
    monkeypatch.setenv("ZSTAR_PYTHON", str(base))
    calls = []

    def run(args, *, env, **kwargs):
        calls.append((args, env["PATH"].split(os.pathsep)[0], env["ZSTAR_PYTHON"]))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(audit.subprocess, "run", run)
    audit.audit(tmp_path, tmp_path / "report.json")
    assert calls == [(["bash", "run.sh", "--dry-run"], str(virtual.parent), str(virtual))]


def test_native_vasp_previews_exit_before_solver_or_file_writes(tmp_path):
    import os
    import shutil
    import subprocess

    import pytest

    if os.name == "nt" or not shutil.which("bash"):
        pytest.skip("This check runs with a POSIX Bash installation")
    env = os.environ.copy()
    env.pop("VASP_PSEUDO_ROOT", None)
    source = Path(__file__).parents[1] / "examples/VASP_Native_Response"
    for name in ("3C_SiC", "AlN"):
        folder = tmp_path / name
        (folder / "run").mkdir(parents=True)
        shutil.copyfile(source / name / "run.sh", folder / "run.sh")
        for filename in ("INCAR", "POSCAR", "KPOINTS"):
            (folder / "run" / filename).write_text("preview fixture\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        for args, expected in ((["--dry-run"], 0), (["--dryrun"], 2),
                               (["--dry-run", "--other"], 2), (["--help"], 0)):
            result = subprocess.run(["bash", "run.sh", *args], cwd=folder, env=env,
                                    capture_output=True, text=True, timeout=10)
            assert result.returncode == expected, result.stderr
            if args == ["--dry-run"]:
                assert "DRY RUN" in result.stdout and "no solver" in result.stdout
        assert set(folder.iterdir()) == {folder / "run", folder / "run.sh"}
        assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before
        (folder / "run" / "INCAR").unlink()
        result = subprocess.run(["bash", "run.sh", "--dry-run"], cwd=folder, env=env,
                                capture_output=True, text=True, timeout=10)
        assert result.returncode == 2 and "Missing run/INCAR" in result.stderr
