# sr1

MCP server for Search-R1 on Flame: `train`, `search`, `status`, and `stop`, over Streamable HTTP. It embeds [`flamepy.app`](https://github.com/xflops/flame) and stays up, so the server itself holds the Flame application: every search model and every training run is a service instance (a Flame session) of one application. A search model's session stays open until the server exits; a training run's closes when it is done. There are no subprocesses and no `uv`.

Based on [xflops/flame `examples/rl/search-r1`](https://github.com/xflops/flame/tree/main/examples/rl/search-r1) (Apache-2.0). Changes: the server initializes the app and declares the services with the `@service` decorator (`src/runtime.py`); the driver loop runs in a thread (`training.py`); `Trainer.publish` uploads the trained model to Hugging Face; the search path (`deep.py`) is new.

| Tool | Does |
|---|---|
| `train` | Trains a new model by GRPO on Flame GPUs and publishes it to Hugging Face as a private repo `<namespace>/<name>`; returns a `job_id` at once |
| `search` | Answers a question with a Hugging Face model that searches the web (DuckDuckGo). It uses the model `train` publishes by default (`<namespace>/<model>`); `model` picks another. Its session stays open between calls, so only the first call pays the load, and several searches run at once on several executors. An executor loads the repo's latest revision when it starts (so executors Flame starts later pick up a newer publish) and keeps it while it runs; a search never changes weights |
| `status` | One job's state (`running`, `published`, `failed`, `stopped`), latest metrics and repo; without `job_id`, the jobs and the loaded search models |
| `stop` | Cancels a running job at its next step |

In `web` mode `search` also returns `sources`, the URLs the model read. Hermes sees the tools prefixed with the server name, e.g. `mcp_sr1_search`.

## Search calls: log and metrics

Every `search` call is appended to `<state dir>/sr1/search_calls.jsonl` (time, model, question, searches, turns, answer, sources, `complete`, `reason`, seconds), to read which questions failed. A call is `complete` when the model searched at least once and gave an answer; otherwise `reason` is `no_search` (it answered or gave up from memory), `no_answer` (it searched but never closed an `<answer>`) or `error`. The `search` result carries `complete` and `reason` too: an answer of a call that is not complete is not evidence.

`/metrics` (no token; the NetworkPolicy limits who can connect) serves Prometheus metrics: `sr1_search_calls_total{model,complete,reason}`, `sr1_search_queries` and `sr1_search_duration_seconds` histograms, and `sr1_loaded_models`. The chart can create a ServiceMonitor for it (`mcp.sr1.metrics`). The cluster's Prometheus may run in agent mode, with no query API; `scripts/eval_run.py` therefore reads `/metrics` itself and keeps the counters of its last run to get a window.

## Layout

```
server.py     MCP app, bearer auth, the four tools
flame.py      the process-wide Flame application: init, service instances (sessions)
training.py   one training run (GRPO loop, in a thread)
jobs.py       job registry and persistence;  deep.py  search models
common.py     shared helpers
src/          the services (@service-declared Rollout and Trainer), retrievers (index.py BM25, web.py DuckDuckGo) and executor-side code Flame installs on its GPU executors (pyproject.toml)
tests/        no Flame or GPU needed
```

`flamepy.app` packages the working directory, so the server runs with this directory as its cwd (`server.py` enforces it). `src/runtime.py` calls `app.init` and exports the `service` declarator; on a Flame executor (`FLAME_INSTANCE_ENDPOINT` set) it initializes nothing and `service` leaves the class alone, so executors never register an application. The Flame application name carries a hash of `src/` and `pyproject.toml`, so a changed package registers a new application.

## Behaviour and limits

- The decorator fixes the executor counts for the whole server: `ALPHASEEK_TRAINERS` trainer replicas (a gang) and `ALPHASEEK_ROLLOUTS` rollout executors per service instance, started up front and autoscaled from there. `train` therefore has no trainer or rollout arguments. Rollout warmup applies to every search model too, so keep it small unless you train
- A search model holds a GPU until the server exits; at most `ALPHASEEK_DEEP_MAX_MODELS` (default 2) are loaded, and a further one is refused, not swapped in. One search runs on one executor, but searches run at once: each is a task of the model's Flame session, and Flame (autoscaling, no instance cap) starts another executor for the pending ones, each of the size `ALPHASEEK_ROLLOUT_RESREQ` declares (a GPU, loading the model on its first question); when no GPU is free it starts none and the searches wait, so the scheduling is Flame's and the server queues nothing. `status` reports `in_flight` per model. One training job runs at a time
- Restarting the server ends running jobs and unloads the search models (checkpoints stay in the Flame cache, but training does not resume yet); `status` then reports such jobs as failed. On shutdown the server stops jobs, closes sessions, and destroys the application
- Web search uses the `ddgs` package (DuckDuckGo): no API key, but unofficial and rate limited, so it is meant for testing and light use. The rollout executor needs outbound network, and a failed query returns no passages instead of failing the question. The models are trained on a Wikipedia-style corpus, so web snippets may lower answer quality, which is worth measuring. Training always uses the BM25 corpus
- Training data is HotpotQA, as in the example. The Hugging Face token reaches the trainer as a Flame task argument when publishing
- vLLM's Triton compiles a small C helper on the first kernel launch, so the GPU executors need a C compiler, libc and Python headers: use the Flame `-devel` executor image (`flame-executor-manager:<tag>-devel`). The executors put the NVIDIA driver container's bin directory first on `PATH`, and its `gcc` cannot start, so `src/toolchain.py` sets `CC=/usr/bin/gcc` when the image has one (and falls back to a wrapper around the driver container's `gcc` when it does not)
- The server's `HF_TOKEN` is passed to the `Rollout` and `Trainer` services as a constructor argument, so executors can load a private model such as one `train` published. Flame keeps constructor arguments in its object cache until the application is destroyed
- The trainer uses fp32 weights, Adam state and a frozen reference per replica on one GPU; a lost trainer executor hangs the NCCL group (example limits)

## Configuration

| Environment | Purpose |
|---|---|
| `ALPHASEEK_MCP_TOKEN` | Bearer token clients must send (secret, required) |
| `HF_TOKEN` | Hugging Face token for publishing and private repos (secret) |
| `ALPHASEEK_HF_NAMESPACE`, `ALPHASEEK_HF_MODEL` | Namespace for published models, and the model name: `train` without `name` publishes `<namespace>/<model>`, and `search` without `model` uses it |
| `ALPHASEEK_WEB_PROVIDER` | The web search provider of `search` (`ddg`) |
| `ALPHASEEK_DEEP_MAX_MODELS` | Bound on loaded search models (default 2) |
| `ALPHASEEK_TRAINERS`, `ALPHASEEK_ROLLOUTS` | Trainer replicas (default 1) and rollout executors per instance (default 1) |
| `ALPHASEEK_ROLLOUT_RESREQ`, `ALPHASEEK_TRAINER_RESREQ` | Executor resources, default `cpu=8,mem=64g,gpu=1` and `cpu=16,mem=128g,gpu=1` |
| `FLAME_ENDPOINT`, `FLAME_CACHE_ENDPOINT`, `FLAME_CA_FILE`, ... | The Flame cluster. Package storage can only be set in `~/.flame/flame.yaml`; the chart mounts one |
| `ALPHASEEK_STATE_DIR` | Job state (default `/data`) |

Run the tests: `cd mcps/sr1 && python3 -m unittest discover -s tests -v` (the HTTP test also needs `mcp<2`, `httpx`, `starlette`).
