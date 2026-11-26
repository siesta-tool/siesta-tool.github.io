# Extending SIESTA

SIESTA is built around two extension points, both defined in `siesta/core/interfaces.py`:

| Extension point | Base class | Discovered by | Guide |
|---|---|---|---|
| Functional module (new analysis, new API endpoints, new CLI job) | `SiestaModule` | Automatic import of `siesta.modules.*.main` | [Adding a module](modules.md) |
| Storage backend (where indices live) | `StorageManager` | `StorageManagerFactory` registry, selected by `storage_type` | [Adding a storage backend](storage.md) |

Modules never talk to storage or Spark directly through their own connections: they use the global
accessors

```python
from siesta.core.storageFactory import get_storage_manager   # the active StorageManager
from siesta.core.sparkManager import get_spark_session        # the shared SparkSession
from siesta.core.config import get_system_config              # the merged system configuration
from siesta.core.logger import timed                          # optional timing wrapper
```

so a module written against the `StorageManager` interface works with any backend.

See also [Contributing](contributing.md) for the development workflow and tests.
