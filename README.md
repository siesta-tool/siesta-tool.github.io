# siesta-tool.github.io

Source of the SIESTA documentation site, published at **https://siesta-tool.github.io/**.

SIESTA (Scalable Infrastructure for Event-Sequence Tailored Analysis) lives in
[siesta-tool/siesta](https://github.com/siesta-tool/siesta). This repository only contains the
documentation, built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).

## Local preview

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
mkdocs serve            # http://127.0.0.1:8000, reloads on save
mkdocs build --strict   # same check as CI
```

## Publishing

`.github/workflows/deploy.yml` builds the site with `mkdocs build --strict` on every push and pull
request to `main`, and deploys pushes to GitHub Pages.

One-time setup in the repository: **Settings → Pages → Build and deployment → Source: GitHub
Actions**.

## Layout

```text
mkdocs.yml                  site configuration and navigation
docs/
  index.md                  landing page
  getting-started/          installation, quickstart, web UI
  configuration/            system configuration, runtime changes, indexing configuration
  usage/                    indexing, pattern language, querying, mining, analyser, manager, tasks, API
  concepts/                 architecture, storage and local files, assumptions & limitations
  extending/                adding modules and storage backends, contributing
  research/                 publications and BibTeX
  assets/                   images, stylesheet
diagrams/
  generate.py               generates the all-in-one and workflow diagrams (draw.io + SVG)
  siesta-architecture.drawio editable diagram (pages: all-in-one image, workflows)
```

Pages document the `main` branch of siesta-tool/siesta. When the code changes (new endpoints,
configuration keys, defaults), update the corresponding page and, if needed, the diagrams:

```bash
python3 diagrams/generate.py /tmp/diagrams
cp /tmp/diagrams/*.svg docs/assets/images/ && cp /tmp/diagrams/*.drawio diagrams/
```

The overview diagram, `docs/assets/images/siesta-architecture.svg`, is a copy of
`siesta-architecture.svg` from the root of siesta-tool/siesta; copy it again when it changes there.

## License

Documentation content © SIESTA contributors. SIESTA is released under the MIT License.
