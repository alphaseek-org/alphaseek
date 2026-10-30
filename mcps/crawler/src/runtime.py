"""The Flame application the crawler service belongs to, and the `service` declarator.

flamepy.app keeps one application per process and `@service` needs it to exist when a class is
declared, so the server initializes it here before it imports `crawler`. The name and the executor
settings come from the environment (the server sets them). On a Flame executor (the service runtime
sets FLAME_INSTANCE_ENDPOINT) nothing is initialized and `service` leaves the class as it is, so an
executor never registers an application of its own.
"""

import os

NAME = os.environ.get("ALPHASEEK_APP", "alphaseek-crawler")
WARMUP = int(os.environ.get("ALPHASEEK_CRAWLER_WARMUP") or 1)
RESREQ = os.environ.get("ALPHASEEK_CRAWLER_RESREQ", "cpu=1,mem=1g")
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
