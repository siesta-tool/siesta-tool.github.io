# API reference

The API is served by FastAPI (default port 8000). The interactive documentation, with request
schemas and examples for every endpoint, is available on a running instance at:

- Swagger UI: `http://<host>:8000/docs`
- ReDoc: `http://<host>:8000/redoc`
- OpenAPI schema: `http://<host>:8000/openapi.json`

Routes are generated from each module's `register_routes()` as `/<module>/<endpoint>`, where
`<module>` is the name of the module's folder. The same document is published in the repository as
[`openapi.json`](https://github.com/siesta-tool/siesta/blob/main/openapi.json), the
[API contract](#the-api-contract).

## Endpoints

The **Task** column says whether a request runs as a [task](tasks.md), i.e. answers at once with
the `X-Siesta-PID` header and sends its body when it finishes.

| Method | Route | Body / parameters | Returns | Task |
|---|---|---|---|---|
| `GET` | `/health` | – | `{"status": "ok", "api_version": ...}` | no |
| `POST` | `/indexing/upload` | multipart form: `log_file`, `log_name`, `storage_namespace`, `clear_existing` | Stored batch name | yes |
| `POST` | `/indexing/run` | JSON [index config](../configuration/indexing.md) | Indexed batches and time, or stream started | yes |
| `GET` | `/indexing/batches` | query: `log_name`, `storage_namespace` | Files waiting to be indexed | no |
| `DELETE` | `/indexing/delete_batch` | query: `batch`, `log_name`, `storage_namespace` | Deletion status | yes |
| `POST` | `/querying/statistics` | JSON [query config](querying.md#query-configuration) | Pair statistics | yes |
| `POST` | `/querying/detection` | JSON query config | Support and matching traces | yes |
| `POST` | `/querying/exploration` | JSON query config | Ranked continuations | yes |
| `POST` | `/generation/run` | JSON [generation config](generation.md#settings) | The new log's batch, statistics and evaluation | yes |
| `GET` | `/generation/download` | query: `log_name`, `storage_namespace`, `batch` | The file (CSV, XES or JSON) | yes |
| `POST` | `/mining/run` | JSON [mining config](mining.md#mining-configuration) | Streamed constraint rows | yes |
| `POST` | `/analyser/directly_follows` | JSON | Pairs (JSON or CSV) | yes |
| `POST` | `/analyser/loop_detection` | JSON | Loops | yes |
| `POST` | `/analyser/durations` | JSON | Durations (JSON or CSV) | yes |
| `POST` | `/analyser/bottlenecks` | JSON | Bottleneck pairs (JSON or CSV) | yes |
| `POST` | `/analyser/attribute_deviations` | JSON | Deviations (JSON, CSV or HTML) | yes |
| `POST` | `/analyser/temporal_deviations` | JSON | Rules (JSON or CSV) | yes |
| `POST` | `/analyser/ngrams` | JSON | Group comparison | yes |
| `POST` | `/analyser/rare_rules` | JSON | Rules | yes |
| `POST` | `/analyser/targeted_rules` | JSON | Rules | yes |
| `POST` | `/analyser/dfg_model` | JSON | `.xml`, PNG or HTML file | yes |
| `POST` | `/analyser/bpmn` | JSON | `.bpmn`, PNG or HTML file | yes |
| `POST` | `/analyser/petri_net` | JSON | `.pnml`, PNG or HTML file | yes |
| `GET` | `/manager/namespaces` | – | Namespaces and their logs | no |
| `GET` | `/manager/log_metadata` | query: `log_name`, `storage_namespace`, `include_alphabet`, `include_indexed_pairs` | Metadata | yes |
| `GET` | `/manager/tables` | query: `log_name`, `storage_namespace` | Table names | no |
| `POST` | `/manager/query` | JSON: `log_name`, `storage_namespace`, `sql`, `row_limit` | Rows | yes |
| `DELETE` | `/manager/delete_log` | query: `log_name`, `storage_namespace` | Deletion status | yes |
| `DELETE` | `/manager/delete_namespace` | query: `storage_namespace` | Deletion status | yes |
| `GET` | `/tasks/list` | query: `state` | Task records | no |
| `GET` | `/tasks/inspect` | query: `pid` | One task record | no |
| `GET` | `/tasks/retrieve` | query: `pid`, `wait` | The task's stored response | no |
| `GET` | `/tasks/logs` | query: `pid`, `since`, `limit` | The task's log lines | no |
| `POST` | `/tasks/cancel` | query: `pid` | Cancellation requested | no |
| `GET` | `/system/config` | – | Effective configuration (secrets masked) | no |
| `GET` | `/system/schema` | – | Every setting with value, source and apply level | no |
| `GET` | `/system/status` | – | Spark, storage, tasks, pending restarts | no |
| `PUT` | `/system/update` | JSON: settings; query: `force`, `timeout` | What changed and was restarted | no |
| `DELETE` | `/system/reset` | query: `keys`, `force`, `timeout` | What changed and was restarted | no |
| `POST` | `/system/restart` | query: `component`, `force`, `timeout` | What was restarted | no |
| `GET` | `/pipelines/operators` | – | The operator catalog | no |
| `POST` | `/pipelines/validate` | JSON pipeline; query: `pipeline_id` | Errors, warnings and stages | no |
| `POST` | `/pipelines/create` | JSON pipeline | The stored pipeline | no |
| `PUT` | `/pipelines/update` | JSON pipeline; query: `pipeline_id`, `version` | The stored pipeline | no |
| `POST` | `/pipelines/set_enabled` | query: `pipeline_id`, `enabled` | The stored pipeline | no |
| `DELETE` | `/pipelines/delete` | query: `pipeline_id` | Deletion status | no |
| `GET` | `/pipelines/list` | – | Stored pipelines | no |
| `GET` | `/pipelines/inspect` | query: `pipeline_id` | One stored pipeline | no |
| `POST` | `/pipelines/run` | JSON: `pipeline_id` or `spec` | The run, node by node | yes |
| `GET` | `/pipelines/runs` | query: `pipeline_id` | Past runs | no |
| `GET` | `/pipelines/run_status` | query: `pid` | The run, node by node, live | no |
| `GET` | `/pipelines/output` | query: `pid`, `node`, `port`, `file`, `as_json` | One output of a node | no |
| `GET` | `/pipelines/alerts` | query: `pipeline_id`, `state`, `since` | Alerts | no |
| `POST` | `/pipelines/acknowledge_alert` | query: `alert_id` | The closed alert | no |
| `GET` | `/pipelines/watchdog` | – | Watchdog state and next trigger times | no |

Details: [Indexing](indexing.md) · [Querying](querying.md) · [Generation](generation.md) ·
[Mining](mining.md) · [Analyser](analyser.md) · [Pipelines](pipelines.md) ·
[Log management](manager.md) · [Tasks](tasks.md) · [Runtime settings](../configuration/runtime.md).

## Status codes

- **Invalid requests** (a missing or mistyped field) are rejected with HTTP **422** and FastAPI's
  `{"detail": [...]}` body before any task starts.
- **Task endpoints** answer with HTTP 200, because the header is sent before the outcome is known.
  Check the body: `{"code": 200, ...}` on success, `{"code": 400, "message": "..."}` for a request
  SIESTA cannot carry out, `{"code": 500, "message": "..."}` for an error. Endpoints that return a
  file answer with the file itself; their failures keep the file's content type. With
  `Prefer: respond-async` they answer **202** instead, and `/tasks/retrieve` serves the result with
  its actual status (see [Asynchronous responses](tasks.md#asynchronous-responses)).
- **`/tasks`** answers 202 (task still running), 404 (unknown pid), 409 (cancelled, interrupted,
  or not cancellable) and 410 (result deleted) with matching HTTP statuses.
- **`/system`** answers 401, 403, 409, 422 and 500 with matching HTTP statuses, see
  [Changing settings at runtime](../configuration/runtime.md#status-codes).
- **`/pipelines`** answers 400 (an invalid definition, with the problems in `details`), 404
  (unknown pipeline, run, output or alert) and 409 (a stale `version` in `update`) with matching
  HTTP statuses.

Error bodies have the same shape everywhere: `{"code": <status>, "message": "..."}`, sometimes
with `details`.

## The API contract

Clients such as the [web UI](../getting-started/ui.md) are built against
[`openapi.json`](https://github.com/siesta-tool/siesta/blob/main/openapi.json), generated from the
routes and the response models in
[`siesta/api/contract.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/api/contract.py).
The contract has its own semantic version, independent of the image version:

- every response carries it in the **`X-Siesta-API-Version`** header, and `/health` returns it as
  `api_version`;
- a **major** version changes when something is removed or renamed, a type changes, or a request
  field becomes required; a **minor** version adds endpoints or fields; a **patch** changes only
  documentation.

For clients:

- **Refuse a server whose major version differs** from the one you were built for. An older minor
  version may lack endpoints added since.
- **Operation ids are `<module>_<endpoint>`**, e.g. `mining_run`, so generated clients get stable
  names.
- **Ignore response fields you do not know**: adding a field is not a breaking change.
- **Send `Prefer: respond-async`** to task endpoints to get real status codes (see above).
- **Browser clients on another origin** must be listed in `cors_origins` (environment variable
  `SIESTA_CORS_ORIGINS`, comma-separated; `*` allows any). The `X-Siesta-PID`,
  `X-Siesta-API-Version` and `Location` headers are then readable. The web UI does not need this:
  its server makes the calls.

When you change the API, see [Adding a module → The API contract](../extending/modules.md#the-api-contract).

## Calling the API from Python

```python
import requests

API = "http://localhost:8000"

# Upload, then index
with open("groundtruth.csv", "rb") as f:
    requests.post(f"{API}/indexing/upload", data={"log_name": "groundtruth"}, files={"log_file": f})

r = requests.post(f"{API}/indexing/run", json={
    "log_name": "groundtruth",
    "field_mappings": {"csv": {"trace_id": "trace_id", "activity": "activity",
                               "start_timestamp": "timestamp"}},
})
print(r.headers["X-Siesta-PID"], r.json()["message"])

# Query
r = requests.post(f"{API}/querying/detection",
                  json={"log_name": "groundtruth", "query": {"pattern": "D A* A"}})
body = r.json()
if body["code"] == 200:
    for hit in body["detected"]:
        print(hit["trace_id"], hit["positions"])
```

See [Tasks → From Python](tasks.md#from-python) for retrieving a result after a dropped connection.
