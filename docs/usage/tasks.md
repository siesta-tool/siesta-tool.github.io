# Tasks

Almost every request runs as a **task**. A task does not depend on the HTTP connection (or
terminal) that started it: if the connection drops, the work continues, and its result can be
retrieved later, also after SIESTA has been restarted. Tasks can be listed, inspected and
cancelled.

## How a request becomes a task

```mermaid
sequenceDiagram
    participant C as Client
    participant A as SIESTA API
    participant T as Task
    C->>A: POST /mining/run
    A->>T: start (queued, then running)
    A-->>C: 200 + X-Siesta-PID header, at once
    T->>T: Spark jobs
    T-->>A: result stored in output/tasks
    A-->>C: result body, on the same connection
    Note over C,A: if the connection broke:<br/>GET /tasks/retrieve?pid=...
```

1. SIESTA registers the task, gives it a **pid** and answers **at once** with the pid in the
   `X-Siesta-PID` header.
2. The task waits for a free slot (at most `max_concurrent_tasks` run at once, default 16), then
   runs. Requests that change the same log also wait for each other; different logs are processed
   in parallel.
3. When it finishes, its response is stored in `output/tasks`, and the body follows on the open
   connection.

```bash
# -i shows the header. Press Ctrl+C before the result arrives
curl -i -X POST http://localhost:8000/mining/run \
  -H "Content-Type: application/json" -d '{"log_name": "orders"}'
```

```text
HTTP/1.1 200 OK
content-type: application/json
x-siesta-pid: 3f6c2a9e8b5d4f0c9a1e7b2d6c8f0a13
...
```

!!! warning "The HTTP status of a task is always 200"
    The header is sent before the outcome is known, so the HTTP status of a task's own response is
    always 200. To see whether it failed, check `code` in the body (`400` invalid request, `500`
    error) or `state` in `/tasks/inspect`.

A few quick lookups answer directly, without a task or pid: `GET /indexing/batches`,
`GET /manager/namespaces`, `GET /manager/tables`, and the `/tasks` and `/system` endpoints.

## States

```mermaid
stateDiagram-v2
    direction LR
    [*] --> queued
    queued --> running : slot free
    running --> completed
    running --> failed : error, or code ≥ 400
    queued --> cancelled : /tasks/cancel
    running --> cancelled : /tasks/cancel
    queued --> interrupted : SIESTA stopped
    running --> interrupted : SIESTA stopped
```

| State | Meaning |
|---|---|
| `queued` | Waiting for a free slot, for another request on the same log, or for a [configuration change](../configuration/runtime.md#draining) to finish. |
| `running` | Executing. |
| `completed` | Finished; its result can be retrieved. |
| `failed` | Raised an error or answered with a `code` of 400 or more; `error` holds the message. |
| `cancelled` | Stopped by `/tasks/cancel`. |
| `interrupted` | SIESTA (or the command-line run) stopped before the task finished. Send its request again. |

## Endpoints

| Method & route | Parameters | Description |
|---|---|---|
| `GET /tasks/list` | `state` (optional) | All tasks, newest first: pid, endpoint, parameters, state, timestamps, error, and the media type of the result. |
| `GET /tasks/inspect` | `pid` | One task record. |
| `GET /tasks/retrieve` | `pid`, `wait` (default `false`) | The task's response, exactly as its own request would have received it. Can be called any number of times. |
| `POST /tasks/cancel` | `pid` | Asks a queued or running task to stop. |

```bash
curl "http://localhost:8000/tasks/list"                     # all tasks
curl "http://localhost:8000/tasks/list?state=running"       # only running ones
curl "http://localhost:8000/tasks/inspect?pid=<pid>"        # one of them
curl "http://localhost:8000/tasks/retrieve?pid=<pid>"       # its result; add &wait=true to wait for it
curl -X POST "http://localhost:8000/tasks/cancel?pid=<pid>"
```

```json title="GET /tasks/inspect?pid=..."
{
  "code": 200,
  "pid": "3f6c2a9e8b5d4f0c9a1e7b2d6c8f0a13",
  "endpoint": "POST /mining/run",
  "params": {"mining_config": {"log_name": "orders", "categories": ["*"], "...": "..."}},
  "state": "completed",
  "submitted_at": "2026-12-18T10:15:02.118342+00:00",
  "started_at": "2026-12-18T10:15:02.120118+00:00",
  "finished_at": "2026-12-18T10:15:24.904551+00:00",
  "cancel_requested": false,
  "error": null,
  "media_type": "application/json"
}
```

`/tasks/retrieve` answers with HTTP **202** while the task is queued or running (unless
`wait=true`), **409** if it was cancelled or interrupted, **410** if its result file has been
deleted, and **404** for an unknown pid.

## Cancelling

`/tasks/cancel` stops the task's Spark jobs at once, and its other work at the next Spark job or
check. What has been done is cleaned up:

- **Indexing** undoes the file it was working on (see
  [Each file all or nothing](indexing.md#each-file-all-or-nothing)); files indexed before it stay
  indexed.
- **Mining** leaves the log to be mined completely by its next run.
- Writes that must not be interrupted halfway (such as committing a table) finish first.

A task that still manages to finish is listed as `completed`. Only tasks of the SIESTA process that
receives the request can be cancelled; a task of another process (e.g. a command-line run) answers
`409`: stop that process to end it.

## History and persistence

Task records (`<pid>.json`) and stored responses (`<pid>.result`) are kept in `output/tasks`, and
the files a task produces in `output/results/<pid>/`. They are still there when SIESTA is started
again. Only the latest `task_history` finished tasks are kept (default 200); older ones are deleted
together with their files. A task that was running when SIESTA stopped is listed as `interrupted`.

Several SIESTA processes sharing the same `output/tasks` folder (e.g. the API and command-line runs)
see each other's tasks.

## From the command line

Command-line runs of `indexer`, `executor`, `miner` and `analyser` are recorded as tasks too (their
endpoint is `CLI <module>`). The `tasks` module shows them, and those of the API, without starting
Spark:

```bash
python main.py tasks --config config/siesta.config.json --list          # one line per task
python main.py tasks --config config/siesta.config.json --inspect <pid>  # the record
python main.py tasks --config config/siesta.config.json --retrieve <pid> # a JSON result, or the path of the result file
```

Ctrl+C ends a command-line run, which is then listed as `interrupted`.

## From Python

```python
import requests

API = "http://localhost:8000"

r = requests.post(f"{API}/mining/run", json={"log_name": "orders"}, stream=True)
pid = r.headers["X-Siesta-PID"]          # available before the body
try:
    result = r.json()                    # waits for the body
except requests.RequestException:
    # The connection broke: the task keeps running. Fetch its result later.
    result = requests.get(f"{API}/tasks/retrieve", params={"pid": pid, "wait": True}).json()

if result["code"] != 200:
    print("failed:", result["message"])
```
