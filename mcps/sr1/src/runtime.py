"""The Flame application the services belong to, and the `service` declarator.

flamepy.app keeps one application per process and `@service` needs it to exist when a class is
declared, so the server initializes it here before it imports `rollout` and `trainer`. The name
and the executor counts come from the environment (the server sets them):

    ALPHASEEK_APP=alphaseek-sr1-<hash> ALPHASEEK_ROLLOUTS=2 ALPHASEEK_TRAINERS=2

On a Flame executor (the service runtime sets FLAME_INSTANCE_ENDPOINT) the same modules are only
imported to run their classes: nothing is initialized and `service` leaves the class as it is, so an
executor never registers an application of its own.
"""

import os

NAME = os.environ.get("ALPHASEEK_APP", "alphaseek-sr1")
ROLLOUTS = int(os.environ.get("ALPHASEEK_ROLLOUTS") or 1)
TRAINERS = int(os.environ.get("ALPHASEEK_TRAINERS") or 1)
ROLLOUT_RESREQ = os.environ.get("ALPHASEEK_ROLLOUT_RESREQ", "cpu=8,mem=64g,gpu=1")
TRAINER_RESREQ = os.environ.get("ALPHASEEK_TRAINER_RESREQ", "cpu=16,mem=128g,gpu=1")
PYTHON_VERSION = "3.12"

if os.environ.get("FLAME_INSTANCE_ENDPOINT"):
    app = None

    def service(**_options):
        return lambda cls: cls
else:
    import flamepy.app as app

    # Dependencies come from the pyproject.toml of the package being run.
    app.init(NAME, python_version=PYTHON_VERSION)
    service = app.service
