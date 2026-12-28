# Web UI

The SIESTA web UI, [**siesta-ui**](https://github.com/siesta-tool/siesta-ui), lives in its own
repository and is published as its own image, `balaktsis/siesta-ui` (also
`ghcr.io/siesta-tool/siesta-ui`). It has a monitoring dashboard and a page for each part of SIESTA:
indexing, querying, mining, analysis, log generation, pipelines, log management, tasks and system
settings.

The UI is a Node server that serves the app and forwards `/api/*` to the SIESTA API. The browser
only talks to the UI, so the API needs no CORS setting and can stay on an internal network.
Everything the UI does goes through the [API](../usage/api.md), so it can also be done with `curl`
or any HTTP client.

!!! warning "No authentication"
    Neither SIESTA nor the UI has authentication: anyone who can open the UI can change and delete
    data. Do not expose it to an untrusted network.

## Run it

=== "Docker Compose (repository)"

    The repository's `docker-compose.yml` already includes the `siesta-ui` service:

    ```bash
    docker compose up -d siesta-api siesta-ui
    ```

    Open <http://localhost:3000>. `SIESTA_UI_PORT` changes the host port. The Swarm file,
    `docker-compose.distributed.yml`, has the same service.

=== "All-in-one compose"

    The compose file of the all-in-one image (`siesta/dockerbase/AllInOne/`) starts the UI next to
    the SIESTA container:

    ```bash
    cd siesta/dockerbase/AllInOne
    cp .env.example .env
    docker compose up -d
    ```

    The UI reaches the API through `SIESTA_API_PORT`, so keep it set (it is in `.env.example`).
    `SIESTA_UI_PORT` (default `3000`) and `SIESTA_UI_IMAGE` change the host port and the image.

=== "Your own compose file"

    Add a service on the same network as the API:

    ```yaml
    siesta-ui:
      image: balaktsis/siesta-ui:latest
      environment:
        - SIESTA_API_URL=http://siesta-api:8000
      ports:
        - '3000:3000'
      depends_on:
        - siesta-api
    ```

=== "Docker run"

    Next to an all-in-one container started as in
    [Installation](installation.md#option-a-all-in-one-docker-image):

    ```bash
    docker run -d --name siesta-ui -p 3000:3000 \
      --add-host=host.docker.internal:host-gateway \
      -e SIESTA_API_URL=http://host.docker.internal:8000 \
      balaktsis/siesta-ui:latest
    ```

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `SIESTA_API_URL` | `http://siesta-api:8000` | The SIESTA API, as the UI server reaches it. |
| `SIESTA_API_URLS` | – | Other SIESTA APIs users may switch to in the UI, comma-separated. |
| `SIESTA_API_URL_CUSTOM` | `false` | `true` lets users enter any API URL. The UI server then sends requests to any address entered, so enable it only where users may reach every address the server can. |
| `PORT` | `3000` | Port of the UI server. |
| `ORIGIN` | – | Public origin, e.g. `https://siesta.example.org`; only needed behind a reverse proxy that does not forward the `Host` header. |
| `BODY_SIZE_LIMIT` | `Infinity` | Largest request body the UI server accepts, e.g. `2G`; uploads go through it. |

Each browser can switch to another API from the API pill in the header, among those the settings
allow.

## Pages

| Page | What it does |
|---|---|
| **Dashboard** | Health, Spark, storage, task slots, live tasks, failures, activity charts, logs. |
| **Tasks** | Every task with its parameters, timings and result; cancel it, or run it again with the same parameters. |
| **Indexing** | Upload with a field mapping guessed from the file, files waiting to be indexed, indexing options, Kafka streams. |
| **Querying** | A pattern editor with the log's activities and a syntax guide; detection, pair statistics, exploration. |
| **Mining** | Constraint mining with all options; results as a filterable table, a rule graph, or CSV. |
| **Analysis** | The twelve analyser methods, with tables, images, HTML and model files. |
| **Generation** | A [synthetic log](../usage/generation.md), learnt from a log or built from a specification; evaluation, download, indexing. |
| **Pipelines** | A drag-and-drop editor (BPMN notation) for [pipelines](../usage/pipelines.md), with live validation, try-outs and run tracing; runs, alerts and the watchdog. |
| **Logs** | Namespaces and logs, a log's contents and tables, an SQL console, deleting logs and namespaces. |
| **System** | Status, every setting with its source and effect, saving changes, reset, restarting Spark or storage. |

Every page shows the running tasks, a picker for the log to work on, the backend's state and its
API version. There is a dark mode.

## Versions

The UI is built against a pinned copy of SIESTA's [API contract](../usage/api.md#the-api-contract).
It reads the backend's API version from `/health` and from the `X-Siesta-API-Version` header:

- a backend with a **different major version** is refused with an "incompatible backend" screen;
- a backend with an **older minor version** gets a warning in the header, since endpoints added
  since then may answer 404.

## Long requests

The UI sends each task request with `Prefer: respond-async`, gets the pid at once, and then waits on
`/tasks/retrieve` (see [Tasks](../usage/tasks.md)). Leaving a page does not stop the task: its
result stays on the Tasks page.

## Developing the UI

You need Node 22 or later and a running SIESTA API (`docker compose up -d siesta-api` in the SIESTA
repository):

```bash
git clone https://github.com/siesta-tool/siesta-ui.git
cd siesta-ui
npm install
cp .env.example .env        # SIESTA_API_URL=http://localhost:8000
npm run dev                 # http://localhost:5173
```

The UI is written in SvelteKit (Svelte 5, TypeScript) with Ionic web components and ECharts. See
its [README](https://github.com/siesta-tool/siesta-ui#readme) for the commands, the project layout
and how to move to a newer API contract.

!!! note "The Streamlit front end"
    The SIESTA repository still contains an older, simpler Streamlit front end in its `ui/` folder
    (`SIESTA_API_URL=http://localhost:8000 streamlit run app.py`, on port 8501). It covers indexing,
    querying, mining, analysis and log management only.
