# Contributing

## Code

The SIESTA code lives in [siesta-tool/siesta](https://github.com/siesta-tool/siesta) and is released
under the MIT License.

```text
main.py                  entry point
siesta/core/             bootstrap, configuration, Spark, storage factory, interfaces
siesta/model/            schemas and table paths
siesta/modules/          index, query, mine, analyser, manager
siesta/storage/          storage managers (S3)
siesta/api/              FastAPI router
siesta/dockerbase/       Docker images (API, Spark, Kafka, UI, AllInOne)
config/                  sample system and task configurations
datasets/                small sample logs (test.csv, test.xes, groundtruth.csv)
tests/                   integration and unit tests, Kafka producer/consumer utilities
ui/                      Streamlit UI
```

A typical development loop uses the [Docker Compose stack](../getting-started/installation.md#option-b-docker-compose-stack),
which mounts the repository into the API container, so code changes only need a container restart.

## Tests

```bash
python3 tests/install_dependencies.py
pytest tests/
```

The integration tests start a local Spark session and expect MinIO on `localhost:9000`
(for example the compose `minio` service); they index small datasets into the `siesta-test` namespace.

## Documentation

This site is built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/) from the
[siesta-tool/siesta-tool.github.io](https://github.com/siesta-tool/siesta-tool.github.io) repository.

```bash
pip install -r requirements.txt
mkdocs serve          # live preview on http://127.0.0.1:8000
mkdocs build --strict # what CI runs
```

Every push to `main` is built and deployed to GitHub Pages by `.github/workflows/deploy.yml`; pull
requests are built (with `--strict`) but not deployed. Use the :material-file-edit-outline: edit
button at the top of any page to propose a change.

The architecture diagrams are generated from `diagrams/generate.py`, which writes the editable
`diagrams/siesta-architecture.drawio` and the SVGs in `docs/assets/images/`:

```bash
python3 diagrams/generate.py diagrams/out
```
