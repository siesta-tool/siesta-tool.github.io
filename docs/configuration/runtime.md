# Changing settings at runtime

When SIESTA runs as a service (the API, or Docker), its [system configuration](system.md) can be
inspected and changed **without restarting it**. The *system manager* owns the configuration and
the components built from it (file manager, task manager, Spark session, storage manager); when a
setting changes, it rebuilds only what depends on that setting.

```bash
curl http://localhost:8000/system/schema           # every setting: value, default, source, what a change needs
curl -X PUT http://localhost:8000/system/update \
  -H "Content-Type: application/json" -d '{"max_concurrent_tasks": 4, "spark_executor_memory": "16g"}'
curl -X DELETE http://localhost:8000/system/reset  # back to the file's settings (?keys=... for some)
curl http://localhost:8000/system/status           # Spark, storage, tasks, settings waiting for a restart
```

Changes are kept in `output/system/overrides.json`, the last [configuration layer](system.md#layers),
so they survive a restart. The file given with `--config` is never written to.

## Endpoints

| Method & route | Parameters | Description |
|---|---|---|
| `GET /system/config` | – | The effective configuration. Secrets are masked (`********`). |
| `GET /system/schema` | – | Every setting with its description, JSON schema, default, value, source (`default`, `env`, `base`, `override`), `apply` level, environment variable, and whether it is secret, locked or waiting for a restart. |
| `GET /system/status` | – | Start time, configuration version, overrides file, `pending_restart`, Spark (master, application, UI URL, memory, active streams), storage manager, task counts per state, running tasks, concurrency limit, history and whether execution is paused, and the local folders. |
| `PUT /system/update` | JSON body: the settings to change; query: `force`, `timeout` | Changes settings and applies them. |
| `DELETE /system/reset` | query: `keys` (repeatable; all if omitted), `force`, `timeout` | Removes runtime changes, going back to the values of the lower layers. |
| `POST /system/restart` | query: `component` (`spark` or `storage`), `force`, `timeout` | Recreates the Spark session (and the storage manager), or only the storage manager, with the current settings. |

These endpoints answer directly; they are not run as [tasks](../usage/tasks.md). The response of a
change lists what `changed`, what was `restarted`, which tasks were `cancelled` and which settings
are `pending_restart`.

The whole configuration returned by `/system/config` can be sent back to `/system/update` with a
few values changed: unchanged values and masked secrets are ignored, so only the changed ones count.

## What a change needs

Each setting has an `apply` level, shown in `/system/schema` and in the tables of
[System configuration](system.md#settings):

| `apply` | Settings | What happens |
|---|---|---|
| `live` | tasks, timing, Kafka, pipelines and the watchdog, `module_defaults`, `admin_token` | Takes effect at once. |
| `storage` | `storage_type`, `s3_region` | New tasks wait until the running ones have finished; then the storage manager is created again. |
| `spark` | Spark settings, S3 endpoint and keys | As for `storage`, but Spark, including its driver JVM, is started again first. |
| `process` | `api`, `output_dir`, `task_dir`, `cors_origins` | Saved, and applied when SIESTA is restarted (listed in `pending_restart`). |

### Draining

A change that needs a restart of Spark or storage **drains** SIESTA first:

1. task execution is paused: new requests are accepted, get their pid, and wait in the queue;
2. running tasks are awaited for at most `timeout` seconds (default 600);
3. Spark and/or the storage manager are recreated with the new settings;
4. execution resumes, and the queued tasks start.

A drain is refused while streams run. With `force=true`, it cancels the running tasks and stops the
streams instead of waiting. If the new settings fail (for example, Spark does not start), the
previous ones are restored and the request fails with status 500.

```bash
# Give Spark more memory now, cancelling whatever runs
curl -X PUT "http://localhost:8000/system/update?force=true" \
  -H "Content-Type: application/json" -d '{"spark_driver_memory": "16g"}'
```

### Status codes

Unlike task endpoints, these endpoints report errors with a matching HTTP status:

| Status | Meaning |
|---|---|
| 401 | `admin_token` is set and the `X-Siesta-Admin-Token` header is missing or wrong. |
| 403 | A locked setting was changed. |
| 409 | Streams are running, or tasks were still running after `timeout`. |
| 422 | An invalid value; `details` lists the validation errors. |
| 500 | The components could not be rebuilt; the previous settings are back in use. |

## Protecting the configuration

- **Locked settings.** Settings in `locked_keys` cannot be changed at runtime; neither can
  `locked_keys` and `overrides_path` themselves. The all-in-one image locks the settings it manages
  (`s3_access_key`, `s3_secret_key`, `api`, `spark_master`).
- **Admin token.** When `admin_token` (or the `SIESTA_ADMIN_TOKEN` variable) is set, `update`,
  `reset` and `restart` need it in the `X-Siesta-Admin-Token` header:

    ```bash
    curl -X PUT http://localhost:8000/system/update -H "X-Siesta-Admin-Token: $TOKEN" \
      -H "Content-Type: application/json" -d '{"task_history": 500}'
    ```

The admin token protects the configuration only; the rest of the API is still unauthenticated.

## From the command line

The `system` module shows or changes the configuration without starting Spark:

```bash
python main.py system --config config/siesta.config.json --schema   # or --show
python main.py system --config config/siesta.config.json --set max_concurrent_tasks=4 spark_executor_memory=16g
python main.py system --config config/siesta.config.json --reset    # all, or the keys given
```

Values given to `--set` are parsed as JSON, or else taken as text. The command writes the overrides
file: an API that is already running applies those changes only when it is restarted. Use
`/system/update` to change a running API.
