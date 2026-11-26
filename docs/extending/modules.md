# Adding a module

A module is a Python package under `siesta/modules/` whose `main.py` defines a subclass of
`SiestaModule`. At start-up SIESTA imports every `siesta.modules.<package>.main`, instantiates every
`SiestaModule` subclass it finds and calls its `startup()`. No registration code is needed.

## The interface

```python
class SiestaModule(ABC):
    name: ClassVar[str] = "Unnamed Module"     # CLI name:  python3 main.py <name> ...
    version: ClassVar[str] = "unversioned"

    def register_routes(self) -> ApiRoutes | None:
        """Return {endpoint: (METHOD, callable[, fastapi_options])}."""

    def startup(self) -> None:
        """Called once when the framework starts."""

    def cli_run(self, args: Any, **kwargs: Any) -> Any:
        """Called in CLI mode with the remaining command-line arguments."""
```

- `register_routes()` maps endpoint names to `("GET" | "POST" | "PUT" | "DELETE", handler)` or
  `(method, handler, options)`, where `options` are passed to FastAPI's route decorator. Each route
  is mounted at **`/<class name in lower case>/<endpoint>`** and tagged with the class name in the
  OpenAPI docs. Handlers are ordinary FastAPI endpoint functions, so Pydantic models, `Body`,
  `Form`, `UploadFile` and `Query` parameters work as usual.
- `cli_run()` receives the arguments after the module name (typically `--<name>_config <file>`).
- A module that returns `None` from `register_routes()` is CLI-only; one that does not implement
  `cli_run()` is API-only.

## Example: trace-length statistics

The module below adds `POST /tracestats/lengths` and the CLI job `tracestats`.

```python title="siesta/modules/tracestats/main.py"
import argparse
import json
from typing import Any, Dict

from pydantic import BaseModel, Field
from pyspark.sql import functions as F

from siesta.core.interfaces import SiestaModule
from siesta.core.storageFactory import get_storage_manager
from siesta.model.StorageModel import MetaData


class TraceStatsConfig(BaseModel):
    log_name: str = Field(..., description="Name of the indexed log")
    storage_namespace: str = Field("siesta", description="Storage namespace")


class TraceStats(SiestaModule):
    name = "tracestats"
    version = "0.1.0"

    def register_routes(self) -> SiestaModule.ApiRoutes | None:
        return {"lengths": ("POST", self.api_lengths)}

    def startup(self) -> None:
        pass

    # --- shared logic -------------------------------------------------------------
    def _lengths(self, config: Dict[str, Any]) -> Dict[str, Any]:
        storage = get_storage_manager()
        metadata = MetaData(storage_namespace=config["storage_namespace"],
                            log_name=config["log_name"])
        metadata = storage.read_metadata_table(metadata)
        events = storage.read_sequence_table(metadata)
        stats = (events.groupBy("trace_id").count()
                       .agg(F.min("count").alias("min"),
                            F.avg("count").alias("avg"),
                            F.max("count").alias("max"))
                       .collect()[0].asDict())
        return {"code": 200, "traces": metadata.trace_count, **stats}

    # --- API ----------------------------------------------------------------------
    def api_lengths(self, config: TraceStatsConfig) -> Any:
        return self._lengths(config.model_dump())

    # --- CLI ----------------------------------------------------------------------
    def cli_run(self, args: Any, **kwargs: Any) -> Any:
        parser = argparse.ArgumentParser(description="Trace-length statistics")
        parser.add_argument("--tracestats_config", required=True)
        parsed, _ = parser.parse_known_args(args)
        with open(parsed.tracestats_config) as f:
            config = TraceStatsConfig(**json.load(f)).model_dump()
        result = self._lengths(config)
        print(result)
        return result
```

```text title="siesta/modules/tracestats/requirements.txt"
# module-specific dependencies (none needed for this example)
```

Use it:

```bash
# API (after restarting SIESTA)
curl -X POST http://localhost:8000/tracestats/lengths \
  -H 'Content-Type: application/json' -d '{"log_name": "groundtruth"}'

# CLI
echo '{"log_name": "groundtruth"}' > ts.json
python3 main.py --config config/siesta.config.json tracestats --tracestats_config ts.json
```

## Conventions used by the built-in modules

- **Pydantic config models with defaults.** Each module defines a `...Config(BaseModel)` with
  `Field(default, description=...)`; the descriptions appear in the OpenAPI docs. Built-in modules
  merge the user's JSON over `Config().model_dump()` defaults.
- **`MetaData` identifies the log.** Build it from `storage_namespace` and `log_name`, then call
  `storage.read_metadata_table(metadata)` to load counts and timestamps.
- **Response shape.** Built-in endpoints return a JSON object with `code` (HTTP-like status), the
  result, and usually `time` (seconds). Large tabular results can be returned as CSV with
  `fastapi.responses.FileResponse` or streamed with `StreamingResponse`.
- **Timing.** Wrap expensive steps with `timed(func, "Prefix: ", *args)` so they are logged when
  `enable_timing` is on.
- **Dependencies.** Put module-specific packages in `siesta/modules/<module>/requirements.txt`;
  `siesta/install_dependencies.py` installs every `requirements.txt` under `siesta/`. Remember to
  add them to the Docker images if you deploy with Docker.
- **UI.** To expose the module in the Streamlit UI, add a page under `ui/modules/` and an entry in
  `MODULES` in `ui/app.py`.
