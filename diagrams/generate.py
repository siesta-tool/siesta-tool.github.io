#!/usr/bin/env python3
"""Generate the SIESTA architecture diagram (all-in-one image + workflows) as
an editable .drawio file and two standalone SVGs from one layout model.

Content follows the main branch of siesta-tool/siesta (routes from each module's
register_routes(), ports/start-up from siesta/dockerbase/AllInOne/render_config.py).

usage: diagram.py <out_dir>
"""
import html
import sys
from pathlib import Path

FONT = "Helvetica, Arial, sans-serif"

# palette (same families as the original draw.io file)
BLUE = ("#dae8fc", "#6c8ebf")
ORANGE = ("#ffe6cc", "#d79b00")
RED = ("#f8cecc", "#b85450")
YELLOW = ("#fff2cc", "#d6b656")
GREEN = ("#d5e8d4", "#82b366")
GREY = ("#f5f5f5", "#666666")
WHITE = "#ffffff"


class Page:
    def __init__(self, pid, name, w, h):
        self.pid, self.name, self.w, self.h = pid, name, w, h
        self.items = []  # draw order
        self._n = 0

    def _id(self, prefix):
        self._n += 1
        return f"{self.pid}-{prefix}{self._n}"

    # lines: list of str | (str, dict(bold, size, color, mono, italic))
    def box(self, x, y, w, h, lines=(), fill=WHITE, stroke="#666666", dashed=False,
            align="center", valign="middle", r=6, size=12, sw=1.2, color="#222222",
            kind="rect", pad=8):
        self.items.append(dict(t="shape", kind=kind, id=self._id("s"), x=x, y=y, w=w, h=h,
                               lines=list(lines), fill=fill, stroke=stroke, dashed=dashed,
                               align=align, valign=valign, r=r, size=size, sw=sw,
                               color=color, pad=pad))

    def text(self, x, y, w, h, lines, align="left", valign="middle", size=12, color="#222222"):
        self.box(x, y, w, h, lines, fill="none", stroke="none", align=align, valign=valign,
                 size=size, color=color, pad=0)

    def edge(self, pts, color="#666666", width=1.5, dashed=False, both=False, label=None,
             label_at=None, arrow=True):
        self.items.append(dict(t="edge", id=self._id("e"), pts=pts, color=color, width=width,
                               dashed=dashed, both=both, label=label, label_at=label_at,
                               arrow=arrow))


def norm(line, size, color):
    if isinstance(line, tuple):
        txt, o = line
    else:
        txt, o = line, {}
    return dict(txt=txt, bold=o.get("bold", False), size=o.get("size", size),
                color=o.get("color", color), mono=o.get("mono", False),
                italic=o.get("italic", False))


# --------------------------------------------------------------------- SVG
def svg_page(p: Page) -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {p.w} {p.h}" '
           f'width="100%" role="img" font-family="{FONT}">',
           f"<title>{html.escape(p.name)}</title>",
           "<defs>"]
    colors = sorted({it["color"] for it in p.items if it["t"] == "edge"})
    for c in colors:
        cid = c.strip("#")
        out.append(f'<marker id="a{cid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="10" '
                   f'markerHeight="10" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
                   f'fill="{c}"/></marker>')
    out.append("</defs>")
    out.append(f'<rect width="{p.w}" height="{p.h}" fill="#ffffff"/>')
    for it in p.items:
        if it["t"] == "shape":
            out.append(svg_shape(it))
        else:
            out.append(svg_edge(it))
    out.append("</svg>")
    return "\n".join(out)


def svg_shape(s):
    x, y, w, h = s["x"], s["y"], s["w"], s["h"]
    dash = ' stroke-dasharray="6 4"' if s["dashed"] else ""
    st = f'fill="{s["fill"]}" stroke="{s["stroke"]}" stroke-width="{s["sw"]}"{dash}'
    g = []
    k = s["kind"]
    if k == "rect" and (s["stroke"] != "none" or s["fill"] != "none"):
        g.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{s["r"]}" {st}/>')
    elif k == "cyl":
        e = min(10, h * 0.18)
        g.append(f'<path d="M{x},{y+e} A{w/2},{e} 0 0 1 {x+w},{y+e} L{x+w},{y+h-e} '
                 f'A{w/2},{e} 0 0 1 {x},{y+h-e} Z" {st}/>')
        g.append(f'<path d="M{x},{y+e} A{w/2},{e} 0 0 0 {x+w},{y+e}" fill="none" '
                 f'stroke="{s["stroke"]}" stroke-width="{s["sw"]}"/>')
    elif k == "doc":
        wave = h * 0.15
        g.append(f'<path d="M{x},{y} H{x+w} V{y+h-wave} C{x+w*0.75},{y+h-2*wave} '
                 f'{x+w*0.25},{y+h+wave/2} {x},{y+h-wave} Z" {st}/>')
    elif k == "ellipse":
        g.append(f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" {st}/>')
    elif k == "actor":
        cx = x + w / 2
        c = s["stroke"]
        g.append(f'<g fill="none" stroke="{c}" stroke-width="1.6">'
                 f'<circle cx="{cx}" cy="{y+8}" r="8" fill="#ffffff"/>'
                 f'<line x1="{cx}" y1="{y+16}" x2="{cx}" y2="{y+40}"/>'
                 f'<line x1="{x}" y1="{y+24}" x2="{x+w}" y2="{y+24}"/>'
                 f'<line x1="{cx}" y1="{y+40}" x2="{x+2}" y2="{y+h}"/>'
                 f'<line x1="{cx}" y1="{y+40}" x2="{x+w-2}" y2="{y+h}"/></g>')
    lines = [norm(l, s["size"], s["color"]) for l in s["lines"]]
    if lines:
        if k == "actor":  # label below
            ty, tx, anchor = y + h + 6, x + w / 2, "middle"
            heights = [l["size"] * 1.3 for l in lines]
        else:
            heights = [l["size"] * 1.3 for l in lines]
            total = sum(heights)
            pad = s["pad"]
            if s["valign"] == "top":
                ty = y + pad + 2
            else:
                ty = y + (h - total) / 2
            if k == "cyl":
                ty += 4
            if s["align"] == "left":
                tx, anchor = x + pad, "start"
            else:
                tx, anchor = x + w / 2, "middle"
        cur = ty
        for l, lh in zip(lines, heights):
            cur += lh
            fam = ' font-family="Courier New, monospace"' if l["mono"] else ""
            wt = ' font-weight="bold"' if l["bold"] else ""
            it = ' font-style="italic"' if l["italic"] else ""
            g.append(f'<text x="{tx}" y="{cur - lh*0.28:.1f}" font-size="{l["size"]}" '
                     f'fill="{l["color"]}" text-anchor="{anchor}"{fam}{wt}{it}>'
                     f'{html.escape(l["txt"])}</text>')
    return "\n".join(g)


def svg_edge(e):
    pts = e["pts"]
    cid = e["color"].strip("#")
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    dash = ' stroke-dasharray="6 4"' if e["dashed"] else ""
    end = f' marker-end="url(#a{cid})"' if e["arrow"] else ""
    start = f' marker-start="url(#a{cid})"' if e["both"] else ""
    g = [f'<path d="{d}" fill="none" stroke="{e["color"]}" stroke-width="{e["width"]}" '
         f'stroke-linejoin="round"{dash}{end}{start}/>']
    if e["label"]:
        lx, ly = e["label_at"] or (
            (pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
        lines = e["label"].split("\n")
        wmax = max(len(t) for t in lines) * 6.2 + 8
        hh = 14 * len(lines) + 4
        g.append(f'<rect x="{lx - wmax/2}" y="{ly - hh/2}" width="{wmax}" height="{hh}" '
                 f'fill="#ffffff" opacity="0.92"/>')
        for i, t in enumerate(lines):
            g.append(f'<text x="{lx}" y="{ly - hh/2 + 14*(i+1) - 1}" font-size="11" '
                     f'text-anchor="middle" fill="#333333">{html.escape(t)}</text>')
    return "\n".join(g)


# ------------------------------------------------------------------ drawio
def drawio(pages) -> str:
    out = ['<mxfile host="drawio" agent="siesta-docs" version="24.7.17">']
    for p in pages:
        out.append(f'<diagram id="{p.pid}" name="{html.escape(p.name)}"><mxGraphModel dx="1400" '
                   f'dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" '
                   f'arrows="1" fold="1" page="1" pageScale="1" pageWidth="{p.w}" '
                   f'pageHeight="{p.h}" background="#ffffff" math="0" shadow="0"><root>'
                   '<mxCell id="0"/><mxCell id="1" parent="0"/>')
        for it in p.items:
            out.append(dio_shape(it) if it["t"] == "shape" else dio_edge(it))
        out.append("</root></mxGraphModel></diagram>")
    out.append("</mxfile>")
    return "\n".join(out)


def dio_label(lines, size, color):
    parts = []
    for l in (norm(x, size, color) for x in lines):
        t = html.escape(l["txt"])
        if l["mono"]:
            t = f'<font face="Courier New">{t}</font>'
        if l["bold"]:
            t = f"<b>{t}</b>"
        if l["italic"]:
            t = f"<i>{t}</i>"
        if l["size"] != size or l["color"] != color:
            t = f'<font style="font-size:{l["size"]}px" color="{l["color"]}">{t}</font>'
        parts.append(t)
    return html.escape("<br>".join(parts), quote=True)


def dio_shape(s):
    base = {"rect": "rounded=1;arcSize=%d;" % max(1, min(20, s["r"] * 100 // max(1, min(s["w"], s["h"])))),
            "cyl": "shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=8;",
            "doc": "shape=document;boundedLbl=1;size=0.2;",
            "ellipse": "ellipse;aspect=fixed;",
            "actor": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;outlineConnect=0;"}[s["kind"]]
    style = (base + "whiteSpace=wrap;html=1;"
             f"fillColor={s['fill'] if s['fill'] != 'none' else 'none'};"
             f"strokeColor={s['stroke'] if s['stroke'] != 'none' else 'none'};"
             f"fontSize={s['size']};fontColor={s['color']};strokeWidth={s['sw']};")
    if s["kind"] != "actor":
        style += f"align={s['align']};verticalAlign={s['valign']};"
        if s["align"] == "left":
            style += f"spacingLeft={s['pad']};"
        if s["valign"] == "top":
            style += "spacingTop=4;"
    if s["dashed"]:
        style += "dashed=1;"
    val = dio_label(s["lines"], s["size"], s["color"])
    return (f'<mxCell id="{s["id"]}" value="{val}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{s["x"]}" y="{s["y"]}" width="{s["w"]}" height="{s["h"]}" '
            f'as="geometry"/></mxCell>')


def dio_edge(e):
    style = ("edgeStyle=none;rounded=1;html=1;fontSize=11;labelBackgroundColor=#ffffff;"
             f"strokeColor={e['color']};strokeWidth={e['width']};"
             f"endArrow={'block' if e['arrow'] else 'none'};endFill=1;")
    if e["both"]:
        style += "startArrow=block;startFill=1;"
    if e["dashed"]:
        style += "dashed=1;"
    (sx, sy), (tx, ty) = e["pts"][0], e["pts"][-1]
    mids = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in e["pts"][1:-1])
    arr = f'<Array as="points">{mids}</Array>' if mids else ""
    val = html.escape((e["label"] or "").replace("\n", "<br>"), quote=True)
    return (f'<mxCell id="{e["id"]}" value="{val}" style="{style}" edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="{sx}" y="{sy}" as="sourcePoint"/>'
            f'<mxPoint x="{tx}" y="{ty}" as="targetPoint"/>{arr}</mxGeometry></mxCell>')


# ================================================================ content
def architecture() -> Page:
    p = Page("arch", "Architecture (all-in-one image)", 1500, 1090)
    B = dict(bold=True)
    p.text(20, 10, 1460, 32, [("SIESTA – all-in-one image  (balaktsis/siesta)", dict(bold=True, size=22))])
    p.text(20, 42, 1460, 22, [("One container on one host. A service is reachable from outside only if its SIESTA_*_PORT "
                               "variable is set (it then binds 0.0.0.0); otherwise it binds 127.0.0.1. All state lives in the /data volume.",
                               dict(size=13, color="#555555"))])

    # host + container frames
    p.box(250, 76, 1235, 1000, [("Docker host", dict(bold=True, color="#666666", size=13))],
          fill="none", stroke="#999999", dashed=True, align="left", valign="top", r=4)
    p.box(300, 104, 1165, 836, [("Container  ·  tini → siesta-entrypoint → supervisord", dict(bold=True, size=14))],
          fill="#fafafa", stroke="#666666", align="left", valign="top", r=6, pad=10)

    # outside actors
    p.box(30, 150, 170, 62, [("Event logs", B), "CSV · XES"], fill=GREY[0], stroke=GREY[1], kind="doc")
    p.box(100, 262, 30, 60, ["Users & apps", ("browser · curl · Web UI", dict(size=11))],
          stroke="#333333", kind="actor")
    p.box(25, 560, 200, 62, [("Optional clients", B), ("Spark/MinIO web UIs · S3 tools", dict(size=11))],
          fill=GREY[0], stroke=GREY[1])

    # published ports
    p.box(280, 277, 40, 30, [("8000", B)], fill="#e1d5e7", stroke="#9673a6", size=11, r=2)
    p.text(255, 250, 120, 22, [("-p 8000:8000", dict(bold=True, size=11))])
    p.box(280, 576, 40, 30, [("…", B)], fill="#e1d5e7", stroke="#9673a6", size=11, r=2, dashed=True)
    p.text(25, 626, 200, 20, [("published via other SIESTA_*_PORT variables", dict(size=10, color="#666666"))], align="center")

    # API
    p.box(350, 150, 450, 455, [("Siesta API – FastAPI / uvicorn on :8000", dict(bold=True, size=15)),
                               ("also the Spark driver (SPARK_DRIVER_MEMORY), app UI :4040", dict(size=11))],
          fill=BLUE[0], stroke=BLUE[1], valign="top")
    rows = [
        ("/indexing/run", "build indices from CSV / XES (or start Kafka streaming)"),
        ("/querying/statistics · detection · exploration", "pattern queries over the indices"),
        ("/mining/run", "incremental Declare constraint discovery"),
        ("/analyser/directly_follows · loop_detection · durations", "process analysis"),
        ("/analyser/attribute_deviations · bottlenecks · temporal_deviations", "deviation and performance analysis"),
        ("/analyser/ngrams · rare_rules · targeted_rules", "comparison of trace groups"),
        ("/analyser/dfg_model · bpmn · petri_net", "process-model discovery"),
        ("/manager/namespaces · log_metadata · tables · query · delete_*", "storage administration, read-only SQL"),
        ("/docs · /health", "Swagger UI · health check"),
    ]
    for i, (route, desc) in enumerate(rows):
        p.box(365, 202 + i * 44, 420, 38, [(route, dict(bold=True, size=11)), (desc, dict(size=11, color="#444444"))],
              fill=WHITE, stroke=BLUE[1], align="left", size=11)

    # Spark
    p.box(860, 150, 580, 300, [("Apache Spark 4.0.1 – standalone cluster", dict(bold=True, size=15))],
          fill=ORANGE[0], stroke=ORANGE[1], valign="top")
    p.box(880, 200, 220, 80, [("Spark master", B), "spark://127.0.0.1:7077", "web UI :8080"],
          fill=WHITE, stroke=ORANGE[1])
    p.box(1190, 200, 230, 80, [("Spark worker", B), "web UI :8081", ("SPARK_WORKER_CORES · _MEMORY", dict(size=11))],
          fill=WHITE, stroke=ORANGE[1])
    p.box(1200, 340, 230, 60, [], fill=WHITE, stroke=ORANGE[1])
    p.box(1190, 330, 230, 60, [("Executors", B), ("SPARK_EXECUTOR_CORES · _MEMORY", dict(size=11))],
          fill=WHITE, stroke=ORANGE[1])
    p.text(880, 320, 300, 90, [("scratch: /data/spark/tmp · /data/spark/work", dict(size=11, color="#555555")),
                               ("Delta Lake + hadoop-aws jars are baked in,", dict(size=11, color="#555555")),
                               ("no internet needed at runtime", dict(size=11, color="#555555"))])

    # MinIO
    p.box(860, 480, 580, 340, [("MinIO – S3 API :9000 · console :9001", dict(bold=True, size=15))],
          fill=RED[0], stroke=RED[1], valign="top", align="left", pad=12)
    p.box(875, 525, 550, 280, [("bucket <storage_namespace> (default \"siesta\") / <log_name>/", B),
                               ("Delta Lake tables", dict(size=11, color="#555555"))],
          fill=WHITE, stroke=RED[1], valign="top")
    tables = ["sequence_table", "activity_index", "pairs_index", "count_table", "metadata_table",
              "trace_metadata_table", "last_checked_table", "declare_constraints/"]
    for i, t in enumerate(tables):
        cx, cy = 895 + (i % 2) * 265, 575 + (i // 2) * 44
        p.box(cx, cy, 245, 36, [(t, dict(mono=True))], fill=RED[0], stroke=RED[1], kind="cyl")
    p.text(895, 752, 520, 46, [("written by /indexing (incremental) and /mining (declare_constraints/, parquet);",
                                dict(size=11, color="#555555")),
                               ("read by /querying, /analyser and /manager", dict(size=11, color="#555555"))])

    # Startup
    p.box(350, 650, 450, 270, [("Start-up – entrypoint, then supervisord in priority order", dict(bold=True, size=13))],
          fill=YELLOW[0], stroke=YELLOW[1], valign="top")
    steps = [[("render_config", B), "env →", "siesta.config.json", "+ supervisord.conf"],
             [("minio", B), "priority 10"],
             [("spark master", B), ("+ worker", B), "priority 20"],
             [("siesta-api", B), "priority 30", "waits for MinIO", "+ master"]]
    for i, st in enumerate(steps):
        p.box(362 + i * 108, 695, 98, 95, st, fill=WHITE, stroke=YELLOW[1], size=10.5)
        if i:
            p.edge([(362 + i * 108 - 10, 742), (362 + i * 108, 742)], width=1.5)
    p.text(392, 800, 400, 110, [("Invalid settings (bad or clashing port, MinIO", dict(size=11, color="#555555")),
                                ("password < 8 chars) stop the container.", dict(size=11, color="#555555")),
                                ("HEALTHCHECK: GET /health every 30 s.", dict(size=11, color="#555555")),
                                ("Ready in about one minute.", dict(size=11, color="#555555"))])

    # config + volume
    p.box(350, 965, 680, 95, [("Configuration", B), ("(docker run -e · compose environment / .env)", dict(size=11)),
                              ("SIESTA_*_PORT · MINIO_ROOT_USER / MINIO_ROOT_PASSWORD · SIESTA_CONFIG_OVERRIDE", dict(size=11)),
                              ("SPARK_WORKER_CORES / _MEMORY · SPARK_DRIVER_MEMORY · SPARK_EXECUTOR_* · SPARK_DAEMON_MEMORY", dict(size=11)),
                              ("SPARK_CORES_MAX · SPARK_SHUFFLE_PARTITIONS · SPARK_DRIVER_HOST / _PORT · SPARK_BLOCKMANAGER_PORT", dict(size=11))],
          fill=YELLOW[0], stroke=YELLOW[1])
    p.box(1110, 960, 330, 100, [("/data volume", B), ("minio/ · spark/tmp · spark/work · output/", dict(size=11))],
          fill=GREEN[0], stroke=GREEN[1], kind="cyl")

    # edges
    p.edge([(115, 212), (115, 255)], color="#999999", dashed=True)
    p.edge([(140, 292), (280, 292)], color=BLUE[1], width=2, label="HTTP · REST + uploads", label_at=(205, 278))
    p.edge([(320, 292), (350, 292)], color=BLUE[1], width=2)
    p.edge([(225, 591), (280, 591)], color=BLUE[1], width=1.5, dashed=True)
    p.edge([(320, 591), (330, 591), (330, 140), (990, 140), (990, 200)], color=BLUE[1], width=1.5, dashed=True,
           label="web UIs :8080 · :8081 · :4040", label_at=(640, 140))
    p.edge([(330, 591), (330, 630), (845, 630), (845, 500), (860, 500)], color=BLUE[1], width=1.5, dashed=True,
           label="S3 :9000 · console :9001", label_at=(600, 630))
    p.edge([(800, 240), (880, 240)], label="submit :7077", label_at=(840, 226))
    p.edge([(1100, 240), (1190, 240)])
    p.edge([(1305, 280), (1305, 330)], label="launch", label_at=(1340, 305))
    p.edge([(1305, 390), (1305, 525)], color=ORANGE[1], width=3, both=True,
           label="s3a:// Delta Lake\nread / write", label_at=(1305, 455))
    p.edge([(800, 585), (875, 585)], color=ORANGE[1], width=2, label="upload log\n(boto3)", label_at=(838, 606))
    p.edge([(1275, 820), (1275, 960)], color=GREEN[1], width=2, both=True, label="/data/minio", label_at=(1275, 890))
    p.edge([(378, 965), (378, 790)], color=YELLOW[1], width=2, label="rendered at start", label_at=(420, 950))

    # legend
    p.box(20, 700, 215, 230, [("Legend", dict(bold=True, size=13))], fill=WHITE, stroke="#999999",
          align="left", valign="top", pad=10)
    leg = [(BLUE[1], 2, False, False, "HTTP request path"),
           (BLUE[1], 1.5, True, False, "web UIs · S3 (optional)"),
           ("#666666", 1.5, False, False, "control (start · submit)"),
           (ORANGE[1], 3, False, True, "data (Delta over s3a://)"),
           (GREEN[1], 2, False, True, "local disk (/data volume)"),
           (YELLOW[1], 2, False, False, "configuration")]
    for i, (c, wdt, dsh, both, t) in enumerate(leg):
        yy = 745 + i * 30
        p.edge([(35, yy), (80, yy)], color=c, width=wdt, dashed=dsh, both=both)
        p.text(90, yy - 12, 140, 24, [(t, dict(size=11))])
    return p


def workflows() -> Page:
    p = Page("flows", "Workflows", 1660, 690)
    p.text(20, 10, 1620, 32, [("Typical SIESTA workflows", dict(bold=True, size=22))])
    p.text(20, 42, 1620, 22, [("Every request goes client → Siesta API. The API runs a Spark job; indices and mined constraints are Delta/"
                               "parquet tables in MinIO, so later requests reuse them without re-reading the raw log.",
                               dict(size=13, color="#555555"))])
    heads = ["Request (HTTP)", "Reads", "Spark job", "Stores in MinIO", "Returns"]
    xs = [190, 485, 780, 1075, 1370]
    for x, h in zip(xs, heads):
        p.text(x, 76, 270, 24, [(h, dict(bold=True, size=13, color="#555555"))], align="center")
    lanes = [
        ("Index a log",
         [("/indexing/run", dict(bold=True)), "log_file (CSV / XES) + index_config"],
         ["the uploaded file", "field_mappings → trace_id, activity, timestamp"],
         ["parse events, assign positions,", "build activity, pair and count indices", "(re-runs add only the new events)"],
         ["sequence_table · activity_index · pairs_index", "count_table · metadata_table", "trace_metadata_table · last_checked_table"],
         ["JSON: status + run time"]),
        ("Pattern query",
         [("/querying/detection", dict(bold=True)), '{"query": {"pattern": "A B"}}', "also statistics · exploration"],
         ["pairs_index · metadata_table", "(count_table for statistics / exploration)"],
         ["prune traces by required pairs,", "match the pattern trace by trace (OpenCEP)"],
         None,
         ["JSON: matching traces and positions"]),
        ("Process analysis",
         [("/analyser/loop_detection", dict(bold=True)), "(likewise: durations, directly_follows,", "bottlenecks, deviations …)"],
         ["sequence_table · metadata_table"],
         ["group events per trace (or grouping_key)", "and compute loops / durations / …"],
         None,
         ["JSON (or CSV / HTML)"]),
        ("Constraint mining",
         [("/mining/run", dict(bold=True)), "categories · support / confidence /", "interest thresholds"],
         ["sequence_table (events added since", "the last run) · activity_index"],
         ["mine Declare: positional · existential ·", "ordered · unordered · negation", "(optionally branched)"],
         ["declare_constraints/ (parquet)", "+ metadata (last mined timestamp)"],
         ["JSON rows (streamed); CSV in output/"]),
        ("Compare & model",
         [("/analyser/", dict(bold=True)), "ngrams · rare_rules · targeted_rules", "dfg_model · bpmn · petri_net"],
         ["sequence_table", "(trace groups via separating_key /", "separating_groups)"],
         ["diff n-grams / rules between groups,", "or discover a model (Spark DFG → pm4py)"],
         None,
         ["JSON comparison · .xml / .bpmn / .pnml", "model, PNG or HTML"]),
        ("Manage logs",
         [("/manager/", dict(bold=True)), "namespaces · log_metadata · tables · query"],
         ["metadata_table, or any table", "(registered as Spark SQL views)"],
         ["read-only SQL (SELECT / WITH / SHOW /", "DESCRIBE / EXPLAIN)"],
         None,
         ["JSON"]),
    ]
    fills = [BLUE, RED, ORANGE, RED, GREY]
    for i, lane in enumerate(lanes):
        y = 108 + i * 92
        p.box(20, y, 150, 76, [(lane[0], dict(bold=True, size=13, color="#ffffff"))], fill="#6c8ebf", stroke="none")
        for j, cell in enumerate(lane[1:]):
            x = xs[j]
            if cell is None:
                p.box(x, y, 270, 76, [("–", dict(color="#999999"))], fill="none", stroke="#bbbbbb", dashed=True, size=11)
            else:
                f, s = fills[j]
                p.box(x, y, 270, 76, cell, fill=f, stroke=s, size=11)
            if j:
                data = j in (2, 3) and lane[j] is not None and cell is not None
                p.edge([(xs[j - 1] + 270, y + 38), (x, y + 38)],
                       color=ORANGE[1] if data else "#666666", width=3 if data else 1.5)
    p.text(20, 662, 1620, 20, [("Arrows into and out of the Spark job are table reads and writes (s3a://, Delta Lake). "
                                "Try every endpoint interactively from Swagger at http://<host>:8000/docs.",
                                dict(size=11, color="#555555"))])
    return p


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    pages = [architecture(), workflows()]
    (out / "siesta-architecture.drawio").write_text(drawio(pages))
    (out / "siesta-all-in-one.svg").write_text(svg_page(pages[0]))
    (out / "siesta-workflows.svg").write_text(svg_page(pages[1]))
    print("ok")
