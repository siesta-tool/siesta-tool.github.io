# Adding a module

Create `siesta/modules/<name>/__init__.py` and `siesta/modules/<name>/main.py`. At startup SIESTA
imports every `siesta.modules.<name>.main`, instantiates each `SiestaModule` subclass defined there
and calls its `startup()`. No registration is needed.

The **folder name is the module's name**: the prefix of its URLs, its command-line name, the
option of its request file (`--<name>_config`) and its key in `module_defaults`.

## A minimal module

```python title="siesta/modules/counting/main.py"
from pydantic import BaseModel

from siesta.api.contract import Body
from siesta.core.interfaces import SiestaModule


class CountConfig(BaseModel):
    log_name: str = "example_log"
    storage_namespace: str = "siesta"


class CountResponse(Body):      # put it in siesta/api/contract.py: it is part of the API contract
    code: int
    events: int


class Counting(SiestaModule):
    def register_routes(self):
        return {"events": ("POST", self.count_events, {"response": CountResponse})}   # POST /counting/events

    def count_events(self, request: CountConfig):
        config = self.merge_config(CountConfig, request)    # defaults < module_defaults < request
        self.require_log(config)
        return {"code": 200, "events": self.storage.read_sequence_table(self.load_metadata(config)).count()}

    def cli_run(self, args):
        return self.count_events(CountConfig(**self.cli_config(args)))    # --counting_config <file>
```

```bash
# API (after restarting SIESTA)
curl -X POST http://localhost:8000/counting/events \
  -H 'Content-Type: application/json' -d '{"log_name": "groundtruth"}'

# Command line
echo '{"log_name": "groundtruth"}' > count.json
python main.py counting --config config/siesta.config.json --counting_config count.json
```

Both runs are recorded as [tasks](../usage/tasks.md). List extra dependencies in a
`requirements.txt` in the module's folder; `siesta/install_dependencies.py` installs every
`requirements.txt` under `siesta/` (remember to add them to the Docker images too).

A new endpoint changes the API contract: see [The API contract](#the-api-contract) below.

## The interface

```python
class SiestaModule(ABC):
    name: ClassVar[str]                      # the package name, set automatically
    cli_as_task: ClassVar[bool] = True       # record command-line runs as tasks
    needs_spark: ClassVar[bool] = True       # start Spark and storage for command-line runs

    def register_routes(self) -> ApiRoutes | None: ...  # {endpoint: (METHOD, handler[, options])}
    def startup(self) -> None: ...                       # called once at startup (API and command line)
    def serve(self) -> None: ...                         # called once before the API serves requests
    def cli_run(self, args, **kwargs) -> Any: ...        # called with the arguments after the module name
```

- **Routes.** `register_routes()` maps endpoint names to `("GET" | "POST" | "PUT" | "DELETE",
  handler)` or `(method, handler, options)`. Each route is mounted at **`/<name>/<endpoint>`**,
  tagged with the name in Swagger, and gets the operation id `<name>_<endpoint>`. Handlers are
  ordinary FastAPI endpoint functions, so Pydantic models, `Body`, `Form`, `UploadFile` and `Query`
  parameters work as usual.
- **Route options.** `options` are passed to FastAPI's route decorator, plus SIESTA's own:
    - `"task": False` runs the endpoint as a plain request, without a pid. Use it for quick
      lookups.
    - `"response": Model` declares the JSON body of a successful response, a model from
      `siesta.api.contract`.
    - `"media_types": ("text/csv", ...)` declares the media types a successful response may have
      instead of JSON.
    - `"media_type": func` names the media type of a response that is not always JSON. `func`
      receives the endpoint's arguments; the media type is sent before the task ends (see
      `media_type` in `siesta/modules/analyser/config.py`).
    - `"errors": {404: "..."}` declares the HTTP statuses of failures, for endpoints that are not
      tasks.
- **Background services.** `serve()` runs only in the API process, never on the command line. The
  pipelines module starts its watchdog there.
- **Command line.** `cli_run()` receives the arguments after the module name. `cli_config(args)`
  reads the file given as `--<name>_config`. The return value becomes the task's result; a returned
  file path is stored as a file result. A module that returns `None` from `register_routes()` is
  command-line only; one that does not implement `cli_run()` is API only.

## Helpers

| Helper | Does |
|---|---|
| `merge_config(Model, request_or_dict)` | Composes a run's configuration: model defaults < `module_defaults` (`"*"`, then `name`) < the keys the request set. Returns a validated dict. |
| `cli_config(args, required=True)` | Reads the JSON file given as `--<name>_config <path>`. |
| `require_log(config)` | Raises `ValueError` if `log_name` is missing or the log has not been indexed. |
| `log_of(config)` / `load_metadata(config)` | A `MetaData` identifying the log, without / with reading its stored metadata. |
| `result_name(config)` | Base name for result files: the base name of `output_path`, or the log name. |
| `export(path, config)` | Command line: copies a result file to `<output_path>_<timestamp>.<ext>`. |
| `bad_request(message)` (`siesta.core.interfaces`) | The standard `{"code": 400, "message": ...}` body. |

## Writing results

Write local files only through `self.files`. Inside a task, files land in
`output/results/<pid>/` and are deleted with the task:

```python
def top_activities(self, request: CountConfig):
    config = self.merge_config(CountConfig, request)
    self.require_log(config)
    events = self.storage.read_sequence_table(self.load_metadata(config))
    counts = events.groupBy("activity").count().orderBy("count", ascending=False)
    path = self.files.write_csv(counts, self.result_name(config))   # streamed, partition by partition
    return self.files.file_response(path)                           # served as text/csv
```

`write_json`, `write_text`, `copy_in` (copy a file produced elsewhere) and `temp_path` (a scratch
file removed when the task ends) work the same way.

## Logging

Log with the standard `logging` module (`logger = logging.getLogger(__name__)`). Every line logged
in a task's thread goes to the console, tagged with the first 8 characters of the pid, and to the
task's [log](../usage/tasks.md#task-logs), which clients read with `/tasks/logs`. If a task starts
worker threads, run their work inside `with bound_to(task):` (`siesta.core.taskManager`, with the
task from `current_task()`), so that their lines, cancellation checks and lock waits count for the
task.

## Concurrency and cancellation

Requests to a module run as tasks, **at the same time, on the same module object**:

- **Keep request state local.** Use local variables or a per-run object (the built-in modules use
  `IndexRun`, `MiningRun`, `AnalysisRun`, `GenerationRun`), never instance attributes.
- **Lock what you change.** Wrap code that changes a log's tables in
  `with log_lock(namespace, log_name):` from `siesta.core.taskManager`. Requests on the same log then
  wait for each other (shown as `queued`), and can be cancelled while they wait.
- **Spark jobs are cancelled with the task.** For long stretches of Python code, call
  `check_cancelled()` now and then; it raises `TaskCancelled` if the task was cancelled.
- **Protect writes that must finish.** Spark jobs started inside `with uncancellable():` are not
  interrupted by a cancellation.
- **Release cached data** with `release_spark_memory()` when a run ends; it only clears the cache if
  no other task or stream is running.

## The API contract

Clients such as [siesta-ui](../getting-started/ui.md) are built against `openapi.json`, generated
from the routes and the response models in `siesta/api/contract.py`. When you change the API:

1. **Declare the response** of a new endpoint (`response`, or `media_types` for files) in its route
   options, with its model in `contract.py`. Response models extend `Body`, which allows extra
   fields.
2. **Raise `API_VERSION`** in `contract.py`: major for a breaking change (an endpoint, parameter or
   field removed or renamed, a type changed, a new required request field), minor for an addition,
   patch for documentation only.
3. **Regenerate the document** with `python -m siesta.api.openapi`, and commit `openapi.json`.
4. **Call the new endpoint** in the conformance scenario of `tests/test_api_contract.py`, which
   checks every real response against the contract and fails for any endpoint it does not call.

The API contract workflow (`.github/workflows/api-contract.yml`) fails a pull request if
`openapi.json` is stale, if the contract changed without a new version, or if a breaking change
(detected with oasdiff) comes without a new major version.

## Conventions used by the built-in modules

- **Layout.** `main.py` (routes, command line), `config.py` (request models), `runner.py` (what a
  run does), and the algorithms in their own files.
- **Pydantic request models with defaults.** Each field has `Field(default, description=...)`; the
  descriptions appear in Swagger.
- **Response shape.** A JSON object with `code` (HTTP-like status), the result, and usually `time`
  (seconds). A `code` of 400 or more marks the task as `failed`. Large tables are written to CSV
  and returned as a file or streamed.
- **Pipelines.** To make a method usable in [pipelines](../usage/pipelines.md), register an
  operator in `siesta/modules/pipelines/operators/` that calls the same entry point as the
  endpoint.
- **UI.** The [web UI](../getting-started/ui.md) is a separate project; a new endpoint appears there
  once siesta-ui syncs the new contract and adds a page or form for it.
