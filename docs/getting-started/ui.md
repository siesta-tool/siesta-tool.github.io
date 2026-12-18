# Web UI

SIESTA ships a standalone [Streamlit](https://streamlit.io/) front end in the `ui/` folder of the
repository. It only calls the existing API endpoints: everything the UI does can also be done with
`curl` or any HTTP client.

## Run it

=== "Python"

    ```bash
    cd ui
    pip install -r requirements.txt
    SIESTA_API_URL=http://localhost:8000 streamlit run app.py
    ```

=== "Docker"

    ```bash
    docker build -f siesta/dockerbase/UI/UI.dockerfile -t siesta/ui .
    docker run -p 8501:8501 -e SIESTA_API_URL=http://host.docker.internal:8000 siesta/ui
    ```

    Run the build from the repository root. The container serves the UI on port 8501.

Open <http://localhost:8501>. The API base URL defaults to the `SIESTA_API_URL` environment
variable (or `http://localhost:8000`) and can be changed in the sidebar at any time.

## Pages

| Page | What it does | API used |
|---|---|---|
| **Home** | Overview of the modules and an API health check | `GET /health`, `GET /manager/namespaces` |
| **Indexer** | Uploads a file and indexes it, or starts a Kafka stream | `/indexing/upload`, `/indexing/run` |
| **Query** | Statistics, detection and exploration queries | `/querying/*` |
| **Miner** | Declare constraint discovery | `/mining/run` |
| **Analyser** | Process models, loops, bottlenecks, deviations, n-gram and rule-based comparisons | `/analyser/*` |
| **Log Manager** | Namespaces, log metadata, tables and ad-hoc SQL; deletion of logs and namespaces | `/manager/*` |

## Long requests

Each request the UI sends runs as a [task](../usage/tasks.md) on the API. If the connection is lost
while the UI waits, it shows the task's pid and the `/tasks/retrieve` URL to fetch the result
from; the work itself continues on the server.
