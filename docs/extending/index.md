# Extending SIESTA

SIESTA is built around two extension points, both defined in
[`siesta/core/interfaces.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/core/interfaces.py):

| Extension point | Base class | Discovered by | Guide |
|---|---|---|---|
| Functional module (new endpoints, new command-line job) | `SiestaModule` | Automatic import of `siesta.modules.*.main` | [Adding a module](modules.md) |
| Storage backend (where the tables live) | `StorageManager` | `StorageManagerFactory` registry, selected by `storage_type` | [Adding a storage backend](storage.md) |

Modules never open their own connections to storage or Spark, and never write local files
directly. They use the shared services that `SiestaModule` provides:

| Property / helper | Gives |
|---|---|
| `self.storage` | The current `StorageManager`. |
| `self.files` | The file manager, for every local file (results, temporary files). |
| `self.system_config` | The current system configuration (read-only). |
| `get_spark_session()` (`siesta.core.sparkManager`) | The shared Spark session. |
| `timed(func, "Prefix: ", ...)` (`siesta.core.timing`) | Logs a step's duration when `enable_timing` is on. |
| `logging.getLogger(__name__)` | Standard logging; lines logged in a task go to its [task log](../usage/tasks.md#task-logs). |

The services are resolved on every access, because the system manager may replace them when the
configuration changes at runtime. A module written against `StorageManager` works with any backend.

See also [Contributing](contributing.md) for the development workflow and tests.
