"""Transfer research inputs and outputs around an upstream terminal environment.

Only repository research inputs and reports cross this boundary. Controller
credentials, plugins, logs and Hermes configuration are never uploaded.
"""

from __future__ import annotations

import hashlib
import io
import os
import shlex
import tarfile
import tempfile
import threading
import uuid
from pathlib import Path, PurePosixPath

MAX_BYTES = 128 * 1024 * 1024
MAX_FILES = 20000
CHUNK = 48 * 1024

# Archives travel through Flame's volume API, separately from terminal RPCs.
# These helpers run under the remote image's Python and return only status/size.
REMOTE = """import pathlib, shutil, sys, tarfile
MAX_BYTES = 134217728
MAX_FILES = 20000
root = pathlib.Path(sys.argv[1])
action = sys.argv[2]
archive = root / sys.argv[3]
if action == 'import':
    if archive.stat().st_size > MAX_BYTES:
        raise ValueError('workspace archive exceeds transfer limit')
    with tarfile.open(archive) as source:
        members = source.getmembers()
        if len(members) > MAX_FILES or sum(m.size for m in members) > MAX_BYTES:
            raise ValueError('workspace exceeds transfer limit')
        for member in members:
            path = pathlib.PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or path.parts[0] not in ('a7k', 'intents', 'report', 'tools'):
                raise ValueError('unsafe workspace archive member')
            dest = root.joinpath(*path.parts)
            if any(p.is_symlink() for p in (dest, *dest.parents)):
                raise ValueError('workspace contains a symlink')
        for member in members:
            dest = root / member.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with source.extractfile(member) as src, dest.open('wb') as out: out.write(src.read())
            dest.chmod(member.mode & 0o777)
    archive.unlink()
elif action == 'export':
    report = root / 'report'
    if report.is_symlink(): raise ValueError('report root is a symlink')
    paths = sorted(report.rglob('*')) if report.exists() else []
    if any(p.is_symlink() for p in paths):
        raise ValueError('report contains a non-regular file')
    files = [p for p in paths if not p.is_dir()]
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError('report contains a non-regular file')
    if len(files) > MAX_FILES or sum(p.stat().st_size for p in files) > MAX_BYTES:
        raise ValueError('reports exceed transfer limit')
    with tarfile.open(archive, 'w:gz') as target:
        for path in files:
            if path.name != 'hermes.md': target.add(path, arcname=str(path.relative_to(report)), recursive=False)
    print(archive.stat().st_size)
elif action == 'discard':
    archive.unlink(missing_ok=True)
elif action == 'aliases':
    repository = pathlib.Path(sys.argv[4])
    repository.mkdir(parents=True, exist_ok=True)
    for name in ('a7k', 'intents', 'tools'):
        dest = repository / name
        if dest.is_symlink() and dest.readlink() == root / name: continue
        if dest.exists() or dest.is_symlink():
            raise ValueError('repository alias would replace an existing path')
        dest.symlink_to(root / name, target_is_directory=True)
elif action == 'reset':
    root.mkdir(parents=True, exist_ok=True)
    for name in ('a7k', 'intents', 'report', 'tools'):
        path = root / name
        if path.is_symlink(): path.unlink()
        elif path.exists(): shutil.rmtree(path)
"""


def _call(environment, action, *args):
    command = "python3 -c " + shlex.quote(REMOTE)
    command += " " + " ".join(
        shlex.quote(str(a)) for a in (environment._alphaseek_workspace, action, environment._alphaseek_archive, *args)
    )
    result = environment._alphaseek_execute(command, cwd="/", timeout=120)
    if result["returncode"]:
        raise RuntimeError(f"workspace {action} failed: {result['output'][:2000]}")
    return result["output"].strip()


def _setting(name, default=""):
    # A one-shot CLI can use an already-running gateway. Read the client's
    # scoped terminal environment instead of a stale gateway process variable.
    try:
        from agent.session_client_env import session_env
    except ImportError:  # standalone transport tests do not import Hermes
        return os.environ.get(name, default)
    return session_env(name, default)


def _inputs(workspace):
    """Follow only the runner's top-level repository links, never nested links."""
    count = total = 0
    with io.BytesIO() as data:
        with tarfile.open(fileobj=data, mode="w:gz") as target:
            for name in ("a7k", "intents", "report", "tools"):
                folder = workspace / name
                scan = folder
                if name == "report" and _setting("ALPHASEEK_RUN"):
                    subject = _setting("ALPHASEEK_INTENT") or _setting("ALPHASEEK_WORKSPACE_INTENT")
                    if subject:
                        scan = folder / subject / _setting("ALPHASEEK_RUN")
                        if not scan.resolve().is_relative_to(folder.resolve()):
                            raise ValueError("report run escapes the workspace")
                if not scan.exists():
                    continue
                for path in sorted(scan.rglob("*")):
                    if name == "tools" and (path.suffix != ".md" or path.parent != folder):
                        continue
                    if "__pycache__" in path.parts or path.name.endswith((".pyc", ".pyo")):
                        continue
                    if path.is_symlink():
                        raise ValueError(f"workspace input is a symlink: {path}")
                    if path.is_dir():
                        continue
                    if not path.is_file():
                        raise ValueError(f"workspace input is not a regular file: {path}")
                    count += 1
                    total += path.stat().st_size
                    if count > MAX_FILES or total > MAX_BYTES:
                        raise ValueError("workspace inputs exceed transfer limit")
                    target.add(path, arcname=str(path.relative_to(workspace)), recursive=False)
        value = data.getvalue()
    if len(value) > MAX_BYTES:
        raise ValueError("workspace archive exceeds transfer limit")
    return value


def _restore(data, report, baseline=None):
    """Validate the complete archive before atomically replacing output files."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as source:
        members = source.getmembers()
        if len(members) > MAX_FILES or sum(m.size for m in members) > MAX_BYTES:
            raise ValueError("reports exceed transfer limit")
        for member in members:
            path = PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or ".." in path.parts or not path.parts:
                raise ValueError("unsafe report archive member")
            destination = report.joinpath(*path.parts)
            if any(p.is_symlink() for p in (destination, *destination.parents)):
                raise ValueError("report destination contains a symlink")
        for member in members:
            with source.extractfile(member) as contents:
                digest = hashlib.sha256(contents.read()).hexdigest()
                unchanged = (baseline or {}).get(member.name) == digest
            if unchanged or PurePosixPath(member.name).name == "hermes.md":
                continue
            destination = report / member.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                temporary = Path(output.name)
                try:
                    with source.extractfile(member) as stream:
                        while block := stream.read(CHUNK):
                            output.write(block)
                    output.flush()
                    os.fchmod(output.fileno(), member.mode & 0o777)
                    os.replace(temporary, destination)
                    if baseline is not None:
                        baseline[member.name] = digest
                finally:
                    temporary.unlink(missing_ok=True)


def synchronize(environment, *, remote_workspace=None):
    """Seed inputs and export after every call, including gateway-owned runs."""
    workspace = Path(os.environ.get("HERMES_HOME", "/opt/data")).resolve() / "workspace"
    # The runner intentionally links this root to the shared/variant reports
    # volume. Pin its canonical target; _restore still rejects nested links.
    report_root = (workspace / "report").resolve()
    environment._alphaseek_workspace = remote_workspace or environment.cwd
    environment._alphaseek_execute = environment.execute
    # NFS clients can cache missing paths and removed inodes independently.
    # Give each cross-client transfer a fresh name and never probe uploads
    # from the sandbox before the cache publishes them.
    environment._alphaseek_archive = f".alphaseek-inputs-{uuid.uuid4().hex}.tar.gz"

    def archive_path():
        return str(PurePosixPath(environment._alphaseek_workspace) / environment._alphaseek_archive)

    baseline = {}
    state_dir = workspace.parent / "workspace-sync-state"
    state_dir.mkdir(exist_ok=True)
    state = state_dir / uuid.uuid4().hex
    state.write_text("pending\n")
    original_cleanup = environment.cleanup
    lock = threading.Lock()
    closed = False

    def export():
        try:
            environment._alphaseek_archive = f".alphaseek-reports-{uuid.uuid4().hex}.tar.gz"
            size = int(_call(environment, "export"))
            if size < 0 or size > MAX_BYTES:
                raise ValueError("report archive exceeds transfer limit")
            with tempfile.TemporaryDirectory(prefix="alphaseek-reports-") as directory:
                archive = Path(directory) / "reports.tar.gz"
                environment.get_file(archive_path(), str(archive))
                if archive.stat().st_size != size:
                    raise ValueError("incomplete report transfer")
                _restore(archive.read_bytes(), report_root, baseline)
            _call(environment, "discard")
            state.write_text("ok\n")
        except Exception as error:
            state.write_text(f"failed: {error}\n")
            raise

    def execute(*args, **kwargs):
        with lock:
            state.write_text("pending\n")
            try:
                return environment._alphaseek_execute(*args, **kwargs)
            finally:
                # CLI completion does not shut down gateway-owned terminals.
                # Flush before returning a tool result so local completion
                # checks and the next workflow step see the report immediately.
                export()

    def cleanup():
        nonlocal closed
        with lock:
            if closed:
                return
            try:
                export()
            finally:
                original_cleanup()
                closed = True

    try:
        _call(environment, "reset")
        data = _inputs(workspace)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as initial:
            for member in initial:
                if member.name.startswith("report/"):
                    with initial.extractfile(member) as contents:
                        baseline[member.name[len("report/") :]] = hashlib.sha256(contents.read()).hexdigest()
        with tempfile.TemporaryDirectory(prefix="alphaseek-inputs-") as directory:
            archive = Path(directory) / "inputs.tar.gz"
            archive.write_bytes(data)
            environment.put_file(str(archive), archive_path())
        _call(environment, "import")
        _call(environment, "aliases", os.environ.get("ALPHASEEK_ROOT", "/opt/alphaseek"))
    except Exception as error:
        state.write_text(f"failed: {error}\n")
        raise
    # The SDK transports its own minimal environment, not the client's ambient
    # variables. Seed only the run metadata; the upstream shell snapshot carries
    # these exports into subsequent terminal commands and report scripts.
    metadata = ("ALPHASEEK_RUN", "ALPHASEEK_INTENT", "ALPHASEEK_WORKSPACE_INTENT", "A7K_VARIANT")
    exports = "export " + " ".join(f"{name}={shlex.quote(_setting(name))}" for name in metadata)
    seeded = environment._alphaseek_execute(exports, cwd="/", timeout=120)
    if seeded["returncode"]:
        raise RuntimeError(f"cannot seed sandbox run metadata: {seeded['output'][:2000]}")
    environment.execute = execute
    environment.cleanup = cleanup
    state.write_text("ok\n")
