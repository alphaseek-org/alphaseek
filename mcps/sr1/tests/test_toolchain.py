import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import toolchain  # noqa: E402


def fake_root(tmp_path):
    (tmp_path / "usr/bin").mkdir(parents=True)
    (tmp_path / "usr/include").mkdir(parents=True)
    gcc = tmp_path / "usr/bin/gcc"
    gcc.write_text('#!/bin/sh\necho "$LD_LIBRARY_PATH $@"\n')
    gcc.chmod(0o755)
    (tmp_path / "usr/include/stdio.h").write_text("")
    return str(tmp_path)


def test_wrapper_runs_the_host_gcc_against_the_host_tree(tmp_path, monkeypatch):
    monkeypatch.delenv("CC", raising=False)
    root = fake_root(tmp_path)
    cc = toolchain.ensure_cc(root, system_gcc=str(tmp_path / "none"), system_headers=str(tmp_path / "none.h"))
    assert os.environ["CC"] == cc
    out = subprocess.run([cc, "a.c", "-O3"], capture_output=True, text=True, check=True).stdout
    assert out.strip() == f"{root}/usr/lib/x86_64-linux-gnu a.c -O3".replace("a.c", f"--sysroot={root} a.c", 1)


def test_leaves_an_existing_cc_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("CC", "/opt/cc")
    root = fake_root(tmp_path)
    assert (
        toolchain.ensure_cc(root, system_gcc=str(tmp_path / "none"), system_headers=str(tmp_path / "none.h"))
        == "/opt/cc"
    )


def test_prefers_the_executors_own_compiler_over_the_one_on_path(tmp_path, monkeypatch):
    monkeypatch.delenv("CC", raising=False)
    root = fake_root(tmp_path)
    gcc = str(tmp_path / "usr/bin/gcc")
    headers = str(tmp_path / "usr/include/stdio.h")
    assert toolchain.ensure_cc(root, system_gcc=gcc, system_headers=headers) == gcc
    assert os.environ["CC"] == gcc


def test_does_nothing_without_a_host_toolchain(tmp_path, monkeypatch):
    monkeypatch.delenv("CC", raising=False)
    assert (
        toolchain.ensure_cc(str(tmp_path), system_gcc=str(tmp_path / "none"), system_headers=str(tmp_path / "none.h"))
        is None
    )
    assert "CC" not in os.environ
