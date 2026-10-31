"""A C compiler for Triton on executors whose `gcc` on PATH does not work.

vLLM compiles a small C helper the first time Triton launches a kernel, with the first `gcc` on PATH
(or $CC). The GPU executors put the NVIDIA driver container's bin directory first on PATH; that gcc
cannot start without its own library path. `ensure_cc` exports CC for Triton:

- the executor's own /usr/bin/gcc when the image has a compiler and libc headers (the -devel image);
- else a wrapper that runs the driver container's gcc against its tree (mounted at /run/nvidia/driver),
  for the compile only, so the executor's library path is left alone.
"""

import os
import stat
import tempfile

HOST_ROOT = os.environ.get("ALPHASEEK_HOST_TOOLCHAIN", "/run/nvidia/driver")
SYSTEM_GCC = "/usr/bin/gcc"
SYSTEM_HEADERS = "/usr/include/stdio.h"

WRAPPER = """#!/bin/sh
export LD_LIBRARY_PATH={root}/usr/lib/x86_64-linux-gnu
exec {root}/usr/bin/gcc --sysroot={root} "$@"
"""


def ensure_cc(root: str = HOST_ROOT, system_gcc: str = SYSTEM_GCC, system_headers: str = SYSTEM_HEADERS) -> str | None:
    """Export CC for Triton unless one is set; returns it, or None when nothing usable is found."""
    if os.environ.get("CC"):
        return os.environ["CC"]
    if os.access(system_gcc, os.X_OK) and os.path.exists(system_headers):
        os.environ["CC"] = system_gcc
        return system_gcc
    if not (os.access(f"{root}/usr/bin/gcc", os.X_OK) and os.path.exists(f"{root}/usr/include/stdio.h")):
        return None
    path = os.path.join(tempfile.mkdtemp(prefix="a7k-cc-"), "cc")
    with open(path, "w") as f:
        f.write(WRAPPER.format(root=root))
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    os.environ["CC"] = path
    return path
