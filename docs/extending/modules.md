# Adding a module

Create `siesta/modules/<name>/__init__.py` and `siesta/modules/<name>/main.py`. At startup SIESTA
imports every `siesta.modules.<name>.main`, instantiates each `SiestaModule` subclass defined there
and calls its `startup()`. No registration is needed.

## A minimal module

```python title="siesta/modules/counter/main.py"
from pydantic import BaseModel

from siesta.core.interfaces import SiestaModule


class CountConfig(BaseModel):
    log_name: str = "example_log"
    storage_namespace: str = "siesta"


class Counting(SiestaModule):
    name = "counter"            # command-line name, and its key in module_defaults
    version = "1.0.0"
    route_prefix = "counting"   # URLs are /counting/<endpoint>

    def register_routes(self):
        return {"events": ("POST", self.count_events)}   # POST /counting/events

    def count_events(self, request: CountConfig):
        config = self.merge_config(CountConfig, request)    # defaults < module_defaults < request
        self.require_log(config)
        return {"code": 200, "events": self.storage.read_sequence_table(self.load_metadata(config)).count()}

    def cli_run(self, args):
        return self.count_events(CountConfig(**self.cli_config(args, "count_config")))
```

```bash
# API (after restarting SIESTA)
curl -X POST http://localhost:8000/counting/events \
  -H 'Content-Type: application/json' -d '{"log_name": "groundtruth"}'

# Command line
echo '{"log_name": "groundtruth"}' > count.json
python main.py counter --config config/siesta.config.json --count_config count.json
```

Both runs are recorded as [tasks](../usage/tasks.md). List extra dependencies in a
`requirements.txt` in the module's folder; `siesta/install_dependencies.py` installs every
`requirements.txt` under `siesta/` (remember to add them to the Docker images too).

## The interface

```python
class SiestaModule(ABC):
    name: ClassVar[str] = "Unnamed Module"   # command-line name and key in module_defaults
    version: ClassVar[str] = "unversioned"
    route_prefix: ClassVar[str] = ""         # URL prefix; defaults to the lowercase class name
    cli_as_task: ClassVar[bool] = True       # record command-line runs as tasks
    needs_spark: ClassVar[bool] = True       # start Spark and storage for command-line runs

    def register_routes(self) -> ApiRoutes | None: ...  # {endpoint: (METHOD, handler[, options])}
    def startup(self) -> None: ...                       # called once at startup
    def cli_run(self, args, **kwargs) -> Any: ...        # called with the arguments after the module name
```

- **Routes.** `register_routes()` maps endpoint names to `("GET" | "POST" | "PUT" | "DELETE",
  handler)` or `(method, handler, options)`. Each route is mounted at
  **`/<route_prefix>/<endpoint>`** and tagged with the prefix in Swagger. Handlers are ordinary
  FastAPI endpoint functions, so Pydantic models, `Body`, `Form`, `UploadFile` and `Query`
  parameters work as usual.
- **Route options.** `options` are passed to FastAPI's route decorator, plus two of SIESTA's own:
    - `"task": False` runs the endpoint as a plain request, without a pid. Use it for quick
      lookups.
    - `"media_type": func` names the media type of a response that is not always JSON. `func`
      receives the endpoint's arguments; the media type is sent before the task ends (see
      `media_type` in `siesta/modules/analyser/config.py`).
- **Command line.** `cli_run()` receives the arguments after the module name, typically
  `--<name>_config <file>`. Its return value becomes the task's result; a returned file path is
  stored as a file result. A module that returns `None` from `register_routes()` is
  command-line only; one that does not implement `cli_run()` is API only.

## Helpers

| Helper | Does |
|---|---|
| `merge_config(Model, request_or_dict)` | Composes a run's configuration: model defaults < `module_defaults` (`"*"`, then `name`) < the keys the request set. Returns a validated dict. |
| `cli_config(args, "flag")` | Reads the JSON file given as `--flag <path>`. |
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

## Concurrency and cancellation

Requests to a module run as tasks, **at the same time, on the same module object**:

- **Keep request state local.** Use local variables or a per-run object (the built-in modules use
  `IndexRun`, `MiningRun`, `AnalysisRun`), never instance attributes.
- **Lock what you change.** Wrap code that changes a log's tables in
  `with log_lock(namespace, log_name):` from `siesta.core.taskManager`. Requests on the same log then
  wait for each other (shown as `queued`), and can be cancelled while they wait.
- **Spark jobs are cancelled with the task.** For long stretches of Python code, call
  `check_cancelled()` now and then; it raises `TaskCancelled` if the task was cancelled.
- **Protect writes that must finish.** Spark jobs started inside `with uncancellable():` are not
  interrupted by a cancellation.
- **Release cached data** with `release_spark_memory()` when a run ends; it only clears the cache if
  no other task or stream is running.

## Conventions used by the built-in modules

- **Layout.** `main.py` (routes, command line), `config.py` (request models), `runner.py` (what a
  run does), and the algorithms in their own files.
- **Pydantic request models with defaults.** Each field has `Field(default, description=...)`; the
  descriptions appear in Swagger.
- **Response shape.** A JSON object with `code` (HTTP-like status), the result, and usually `time`
  (seconds). A `code` of 400 or more marks the task as `failed`. Large tables are written to CSV
  and returned as a file or streamed.
- **UI.** To expose the module in the Streamlit UI, add a page under `ui/modules/` and an entry in
  `MODULES` in `ui/app.py`.
