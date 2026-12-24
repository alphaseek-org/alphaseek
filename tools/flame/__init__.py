"""Load the upstream Flame terminal backend with AlphaSeek workspace transfer."""

import os
import sys
import hashlib
import json

# Hermes replaces PYTHONPATH at startup. Keep these dependencies separate from
# its managed environment, and append them so Hermes's own dependencies win.
PYLIBS = os.environ.get("ALPHASEEK_PYLIBS", "/opt/alphaseek/pylibs")
if os.path.isdir(PYLIBS) and PYLIBS not in sys.path:
    sys.path.append(PYLIBS)


def register(ctx):
    from hermes_flamepy.provider import FlameProvider

    from .workspace import _setting, synchronize

    class WorkspaceProvider(FlameProvider):
        def create_environment(self, **kwargs):
            kwargs["image"] = kwargs.get("image") or os.environ.get("ALPHASEEK_SANDBOX_IMAGE")
            volumes = ctx.get_config("volumes", {})
            if not isinstance(volumes, dict) or "/mnt/alphaseek" not in volumes.values():
                raise ValueError(
                    "Configure an existing Flame volume at /mnt/alphaseek in alphaseek-flame.settings.volumes"
                )
            # A volume is shared by workers. Never reset another run's or
            # terminal's files when importing the controller workspace.
            identity = [
                str(ctx.state.data_dir),
                str(kwargs.get("task_id", "default")),
                _setting("ALPHASEEK_RUN"),
                _setting("ALPHASEEK_INTENT"),
                _setting("ALPHASEEK_WORKSPACE_INTENT"),
                _setting("A7K_VARIANT"),
                kwargs["image"] or ctx.get_config("image", "python:3.12-slim"),
            ]
            key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
            kwargs["task_id"] = f"alphaseek-{key}"
            kwargs["cwd"] = f"/mnt/alphaseek/workspaces/{key}"
            environment = super().create_environment(**kwargs)
            try:
                synchronize(environment, remote_workspace=kwargs.get("cwd"))
            except Exception:
                environment.cleanup()
                raise
            return environment

    ctx.register_terminal_environment_provider(WorkspaceProvider(ctx))
