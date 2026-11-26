# Log management

The log manager (`Manager`) is an API-only module for inspecting and administering stored logs.

| Method & route | Parameters | Description |
|---|---|---|
| `GET /manager/namespaces` | – | All storage namespaces with the logs stored in each. |
| `GET /manager/log_metadata` | `log_name`, `storage_namespace`, `include_alphabet`, `include_indexed_pairs` | Stored metadata of a log: trace and event counts, first/last timestamps and more. `include_alphabet` adds the activity alphabet and `include_indexed_pairs` the set of indexed pairs (each needs a distinct scan). |
| `GET /manager/tables` | `log_name`, `storage_namespace` | Table names available for ad-hoc SQL. |
| `POST /manager/query` | JSON body: `log_name`, `storage_namespace`, `sql`, `row_limit` (default 1000) | Runs a **read-only** SQL statement (`SELECT`, `WITH`, `SHOW`, `DESCRIBE`, `EXPLAIN`) with Spark; every table of the log is registered as a temporary view. |
| `DELETE /manager/delete_log` | `log_name`, `storage_namespace` | Permanently deletes a log and all its tables. |
| `DELETE /manager/delete_namespace` | `storage_namespace` | Permanently deletes a namespace and every log in it. |

`GET`/`DELETE` parameters are query-string parameters.

## Examples

```bash
# What is stored?
curl http://localhost:8000/manager/namespaces

# Metadata of one log, including its activity alphabet
curl "http://localhost:8000/manager/log_metadata?log_name=groundtruth&storage_namespace=siesta&include_alphabet=true"

# Which tables can I query?
curl "http://localhost:8000/manager/tables?log_name=groundtruth&storage_namespace=siesta"

# Ad-hoc SQL: the most frequent pairs in the count table
curl -X POST http://localhost:8000/manager/query \
  -H 'Content-Type: application/json' \
  -d '{"log_name": "groundtruth", "storage_namespace": "siesta",
       "sql": "SELECT source, target, total_completions FROM count_table ORDER BY total_completions DESC",
       "row_limit": 10}'

# Delete a log
curl -X DELETE "http://localhost:8000/manager/delete_log?log_name=groundtruth&storage_namespace=siesta"
```

The table names accepted by `/manager/query` are those listed in
[Storage layout](../concepts/storage.md).
