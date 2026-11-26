# API reference

The API is served by FastAPI (default port 8000). The interactive documentation, with request
schemas and examples for every endpoint, is available on a running instance at:

- Swagger UI: `http://<host>:8000/docs`
- ReDoc: `http://<host>:8000/redoc`
- OpenAPI schema: `http://<host>:8000/openapi.json`

Routes are generated from each module's `register_routes()` as
`/<module class name in lower case>/<endpoint>`.

## Endpoints

| Method | Route | Body / parameters | Returns | Docs |
|---|---|---|---|---|
| `GET` | `/health` | – | `{"status": "ok", ...}` | – |
| `POST` | `/indexing/run` | multipart form: `index_config` (JSON string), `log_file` (optional) | Status and time | [Indexing](indexing.md) |
| `POST` | `/querying/statistics` | JSON query config | Pair statistics | [Querying](querying.md#statistics) |
| `POST` | `/querying/detection` | JSON query config | Matching traces | [Querying](querying.md#detection) |
| `POST` | `/querying/exploration` | JSON query config | Ranked continuations | [Querying](querying.md#exploration) |
| `POST` | `/mining/run` | JSON mining config | Streamed constraint rows | [Mining](mining.md) |
| `POST` | `/analyser/directly_follows` | JSON | Pairs (JSON or CSV) | [Analyser](analyser.md#directly_follows) |
| `POST` | `/analyser/loop_detection` | JSON | Loops | [Analyser](analyser.md#loop_detection) |
| `POST` | `/analyser/durations` | JSON | Durations (JSON or CSV) | [Analyser](analyser.md#durations) |
| `POST` | `/analyser/bottlenecks` | JSON | Bottleneck pairs (JSON or CSV) | [Analyser](analyser.md#bottlenecks) |
| `POST` | `/analyser/attribute_deviations` | JSON | Deviations (JSON, CSV or HTML) | [Analyser](analyser.md#attribute_deviations) |
| `POST` | `/analyser/temporal_deviations` | JSON | Rules (JSON or CSV) | [Analyser](analyser.md#temporal_deviations) |
| `POST` | `/analyser/ngrams` | JSON | Group comparison | [Analyser](analyser.md#group-comparison-ngrams-rare_rules-targeted_rules) |
| `POST` | `/analyser/rare_rules` | JSON | Rules | [Analyser](analyser.md#group-comparison-ngrams-rare_rules-targeted_rules) |
| `POST` | `/analyser/targeted_rules` | JSON | Rules | [Analyser](analyser.md#group-comparison-ngrams-rare_rules-targeted_rules) |
| `POST` | `/analyser/dfg_model` | JSON | `.xml`, PNG or HTML file | [Analyser](analyser.md#process-models-dfg_model-bpmn-petri_net) |
| `POST` | `/analyser/bpmn` | JSON | `.bpmn`, PNG or HTML file | [Analyser](analyser.md#process-models-dfg_model-bpmn-petri_net) |
| `POST` | `/analyser/petri_net` | JSON | `.pnml`, PNG or HTML file | [Analyser](analyser.md#process-models-dfg_model-bpmn-petri_net) |
| `GET` | `/manager/namespaces` | – | Namespaces and logs | [Log management](manager.md) |
| `GET` | `/manager/log_metadata` | query: `log_name`, `storage_namespace`, `include_alphabet`, `include_indexed_pairs` | Metadata | [Log management](manager.md) |
| `GET` | `/manager/tables` | query: `log_name`, `storage_namespace` | Table names | [Log management](manager.md) |
| `POST` | `/manager/query` | JSON: `log_name`, `storage_namespace`, `sql`, `row_limit` | Rows | [Log management](manager.md) |
| `DELETE` | `/manager/delete_log` | query: `log_name`, `storage_namespace` | Deletion status | [Log management](manager.md) |
| `DELETE` | `/manager/delete_namespace` | query: `storage_namespace` | Deletion status | [Log management](manager.md) |

## Status codes

Most handlers report errors in the JSON body as `{"code": 400, "message" | "error": "..."}` while the
HTTP status is still 200, so check the `code` field. File-returning endpoints answer with the file
itself.

## Calling the API from Python

```python
import json, requests

API = "http://localhost:8000"

with open("groundtruth.csv", "rb") as f:
    r = requests.post(f"{API}/indexing/run",
                      data={"index_config": json.dumps({
                          "log_name": "groundtruth",
                          "field_mappings": {"csv": {"trace_id": "trace_id", "activity": "activity",
                                                     "start_timestamp": "timestamp"}}})},
                      files={"log_file": f})
print(r.json())

r = requests.post(f"{API}/querying/detection",
                  json={"log_name": "groundtruth", "query": {"pattern": "D A* A"}})
for hit in r.json()["detected"]:
    print(hit["trace_id"], hit["positions"])
```
