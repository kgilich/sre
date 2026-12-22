"""A small builder for Grafana dashboards. Standard library only.

    dashboard = Dashboard("my-service", "My service", "What it answers.", tags=["service"])
    dashboard.variable("instance", 'label_values(up{job="my-service"}, instance)')
    dashboard.row("Traffic")
    dashboard.timeseries("Requests", 'sum(rate(http_requests_total[$__rate_interval]))',
                         unit="reqps", description="...")

Panels flow left to right on Grafana's 24-column grid and wrap by themselves.
"""

from dataclasses import dataclass, field

GREEN, YELLOW, ORANGE, RED, BLUE = "green", "yellow", "orange", "red", "blue"
UID_PREFIX = "sre-"
PROMETHEUS = {"type": "prometheus", "uid": "${datasource}"}
LOKI = {"type": "loki", "uid": "${loki}"}
TEMPO = {"type": "tempo", "uid": "${tempo}"}


@dataclass
class Q:
    """One query of a panel."""

    expr: str
    legend: str = ""
    instant: bool = False
    table: bool = False


def steps(*pairs, base=GREEN):
    """steps((0.8, YELLOW), (0.9, RED)) -> green, then yellow from 0.8, then red from 0.9."""
    return [{"color": base, "value": None}] + [{"color": c, "value": v} for v, c in pairs]


def link(uid: str, **variables) -> str:
    """URL of another toolkit dashboard that keeps the time range."""
    query = "".join(f"&var-{k}={v}" for k, v in variables.items())
    return f"/d/{UID_PREFIX}{uid}?${{__url_time_range}}&var-datasource=${{datasource}}{query}"


@dataclass
class Dashboard:
    uid: str
    title: str
    description: str
    tags: list = field(default_factory=list)
    time_from: str = "now-3h"
    refresh: str = "1m"
    panels: list = field(default_factory=list)
    variables: list = field(default_factory=list)
    _x: int = 0
    _y: int = 0
    _row_height: int = 0
    _collapsed: dict | None = None

    def __post_init__(self):
        self.datasource("datasource", "Prometheus", "prometheus")

    # Variables

    def datasource(self, name, label, kind):
        self.variables.append({
            "name": name, "label": label, "type": "datasource", "query": kind,
            "current": {}, "hide": 0, "includeAll": False, "multi": False, "options": [],
            "refresh": 1, "regex": "",
        })

    def variable(self, name, query, label=None, multi=True, include_all=True, regex=""):
        """A variable filled from Prometheus labels. "All" is `.*`, so it also matches
        series without the label: single-cluster setups need no `cluster` label."""
        definition = " ".join(query.split())
        self.variables.append({
            "name": name, "label": label or name.replace("_", " ").capitalize(), "type": "query",
            "datasource": PROMETHEUS, "definition": definition,
            "query": {"query": definition, "refId": "variable"},
            "refresh": 2, "sort": 1, "regex": regex, "hide": 0, "options": [],
            "multi": multi, "includeAll": include_all,
            **({"allValue": ".*", "current": {"text": "All", "value": "$__all"}} if include_all else {"current": {}}),
        })

    def textbox(self, name, label, default=""):
        self.variables.append({
            "name": name, "label": label, "type": "textbox", "query": default, "hide": 0,
            "current": {"text": default, "value": default}, "options": [{"text": default, "value": default, "selected": True}],
        })

    # Layout

    def row(self, title, collapsed=False):
        self._finish_line()
        self._collapsed = None
        row = {
            "type": "row", "title": title, "collapsed": collapsed, "panels": [],
            "gridPos": {"x": 0, "y": self._y, "w": 24, "h": 1},
        }
        self.panels.append(row)
        self._y += 1
        if collapsed:
            self._collapsed = row

    def _finish_line(self):
        self._y += self._row_height
        self._x = self._row_height = 0

    def _place(self, w, h):
        if self._x + w > 24:
            self._finish_line()
        position = {"x": self._x, "y": self._y, "w": w, "h": h}
        self._x += w
        self._row_height = max(self._row_height, h)
        return position

    # Panels

    def _panel(self, kind, title, queries, description, w, h, unit=None, thresholds=None, decimals=None,
               minimum=None, maximum=None, custom=None, options=None, overrides=None, mappings=None,
               color=None, links=None, transformations=None, datasource=PROMETHEUS, no_value=None):
        if isinstance(queries, (str, Q)):
            queries = [queries]
        targets = []
        for i, q in enumerate(queries):
            q = q if isinstance(q, Q) else Q(q)
            targets.append({
                "refId": chr(65 + i), "datasource": datasource, "expr": q.expr.strip(), "editorMode": "code",
                "legendFormat": q.legend or "__auto", "instant": q.instant, "range": not q.instant,
                "format": "table" if q.table else "time_series",
            })
        defaults = {
            "unit": unit or "short",
            "color": color or {"mode": "palette-classic"},
            "custom": custom or {},
            "mappings": mappings or [],
            "thresholds": {"mode": "absolute", "steps": thresholds or steps()},
            "links": [{"title": t, "url": u} for t, u in (links or [])],
        }
        for key, value in (("decimals", decimals), ("min", minimum), ("max", maximum), ("noValue", no_value)):
            if value is not None:
                defaults[key] = value
        panel = {
            "type": kind, "title": title, "description": description, "datasource": datasource,
            "gridPos": self._place(w, h), "targets": targets,
            "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
            "options": options or {}, "transformations": transformations or [],
        }
        (self._collapsed["panels"] if self._collapsed else self.panels).append(panel)
        return panel

    def stat(self, title, query, *, description, unit=None, thresholds=None, w=4, h=4, sparkline=True, **kw):
        """One number. Coloured only when thresholds are given."""
        color = {"mode": "thresholds"} if thresholds else {"mode": "fixed", "fixedColor": "text"}
        q = query if isinstance(query, Q) else Q(query, instant=not sparkline)
        return self._panel("stat", title, q, description, w, h, unit, thresholds, color=color, options={
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "colorMode": "value", "graphMode": "area" if sparkline else "none",
            "textMode": "value", "justifyMode": "auto", "orientation": "auto",
        }, **kw)

    def timeseries(self, title, queries, *, description, unit=None, w=12, h=8, stack=False, thresholds=None,
                   legend_table=False, colors=None, dashed=(), minimum=0, **kw):
        """Lines over time.

        thresholds  drawn as dashed lines
        colors      {"legend name": color}; use for series whose meaning is fixed (errors, limits)
        dashed      legend names drawn dashed and unstacked, for limits and capacity
        """
        overrides = [
            {"matcher": {"id": "byName", "options": name},
             "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
            for name, c in (colors or {}).items()
        ] + [
            {"matcher": {"id": "byName", "options": name}, "properties": [
                {"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [8, 8]}},
                {"id": "custom.fillOpacity", "value": 0},
                {"id": "custom.stacking", "value": {"mode": "none", "group": "A"}},
            ]} for name in dashed
        ]
        legend = {"showLegend": True, "placement": "bottom", "displayMode": "list", "calcs": []}
        if legend_table:
            legend.update(displayMode="table", placement="right", calcs=["lastNotNull", "max"], sortBy="Last *", sortDesc=True)
        return self._panel("timeseries", title, queries, description, w, h, unit, thresholds, minimum=minimum,
            overrides=overrides + kw.pop("overrides", []), custom={
                "drawStyle": "line", "lineWidth": 1, "fillOpacity": 25 if stack else 8,
                "showPoints": "never", "spanNulls": False, "axisSoftMin": 0,
                "stacking": {"mode": "normal" if stack else "none", "group": "A"},
                "thresholdsStyle": {"mode": "dashed" if thresholds else "off"},
            }, options={"legend": legend, "tooltip": {"mode": "multi", "sort": "desc"}}, **kw)

    def bars(self, title, query, *, description, legend, unit=None, w=12, h=8, thresholds=None, **kw):
        """Horizontal bars, one per series, for rankings. Use topk() and sort_desc()."""
        color = {"mode": "thresholds"} if thresholds else {"mode": "fixed", "fixedColor": BLUE}
        return self._panel("bargauge", title, Q(query, legend, instant=True), description, w, h, unit, thresholds,
            minimum=0, color=color, options={
                "orientation": "horizontal", "displayMode": "basic", "valueMode": "text", "showUnfilled": True,
                "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                "sizing": "manual", "minVizHeight": 16, "maxVizHeight": 28, "namePlacement": "left",
            }, **kw)

    def heatmap(self, title, query, *, description, unit="s", w=12, h=8, **kw):
        """Latency distribution. The query must be sum by (le) (rate(..._bucket[...]))."""
        panel = self._panel("heatmap", title, Q(query, "{{le}}"), description, w, h, unit, options={
            "calculate": False, "cellGap": 1, "cellValues": {}, "filterValues": {"le": 1e-9},
            "color": {"mode": "scheme", "scheme": "Blues", "steps": 64, "exponent": 0.5, "fill": "blue"},
            "yAxis": {"unit": unit, "axisPlacement": "left"}, "rowsFrame": {"layout": "auto"},
            "tooltip": {"mode": "single", "yHistogram": False}, "legend": {"show": False},
        }, **kw)
        panel["targets"][0]["format"] = "heatmap"
        return panel

    def timeline(self, title, query, *, description, legend, states, w=24, h=8, **kw):
        """States over time. states: {"value": ("text", color)}"""
        return self._panel("state-timeline", title, Q(query, legend), description, w, h, color={"mode": "thresholds"},
            mappings=[{"type": "value", "options": {
                value: {"text": text, "color": color, "index": i} for i, (value, (text, color)) in enumerate(states.items())
            }}], custom={"fillOpacity": 80, "lineWidth": 0}, options={
                "showValue": "never", "mergeValues": True, "rowHeight": 0.8,
                "legend": {"showLegend": True, "displayMode": "list", "placement": "bottom"},
                "tooltip": {"mode": "single"},
            }, **kw)

    def table(self, title, columns, *, description, by, w=24, h=9, sort=None, links=None, hide=(), **kw):
        """One row per combination of the labels in `by`, one column per query.

        by       {"label": "Column title"}
        columns  [("Column title", query, unit, thresholds or None), ...]
        links    {"Column title": url}; ${__data.fields["Column title"]} inserts a cell of the row
        """
        queries = [Q(query, instant=True, table=True) for _, query, _, _ in columns]
        # With a single query Grafana names the column "Value", with more "Value #A", "Value #B", ...
        source = (lambda i: "Value") if len(columns) == 1 else (lambda i: f"Value #{chr(65 + i)}")
        rename = {**by, **{source(i): c[0] for i, c in enumerate(columns)}}
        order = {name: i for i, name in enumerate(rename)}
        overrides = []
        for name, _, unit, thresholds in columns:
            properties = [{"id": "unit", "value": unit}]
            if thresholds:
                properties += [
                    {"id": "thresholds", "value": {"mode": "absolute", "steps": thresholds}},
                    {"id": "color", "value": {"mode": "thresholds"}},
                    {"id": "custom.cellOptions", "value": {"type": "color-text"}},
                ]
            overrides.append({"matcher": {"id": "byName", "options": name}, "properties": properties})
        for name, url in (links or {}).items():
            overrides.append({"matcher": {"id": "byName", "options": name}, "properties": [
                {"id": "links", "value": [{"title": "Open", "url": url}]},
            ]})
        transformations = [{"id": "merge", "options": {}}] if len(columns) > 1 else []
        transformations += [
            {"id": "filterFieldsByName", "options": {"include": {"names": list(rename)}}},
            {"id": "organize", "options": {"indexByName": order, "renameByName": rename, "excludeByName": {}}},
        ]
        return self._panel("table", title, queries, description, w, h, overrides=overrides,
            color={"mode": "fixed"}, custom={"align": "auto", "filterable": True}, options={
                "showHeader": True, "cellHeight": "sm",
                "sortBy": [{"displayName": sort, "desc": True}] if sort else [],
            }, transformations=transformations, **kw)

    def logs(self, title, query, *, description, w=24, h=10):
        panel = self._panel("logs", title, Q(query), description, w, h, datasource=LOKI, options={
            "showTime": True, "wrapLogMessage": True, "enableLogDetails": True, "sortOrder": "Descending",
            "dedupStrategy": "none", "prettifyLogMessage": False, "showLabels": False, "showCommonLabels": False,
        })
        panel["targets"][0].update(queryType="range", maxLines=500)
        return panel

    def traces(self, title, query, *, description, w=24, h=10):
        panel = self._panel("table", title, [], description, w, h, datasource=TEMPO, options={"showHeader": True})
        panel["targets"] = [{
            "refId": "A", "datasource": TEMPO, "queryType": "traceql", "query": query, "limit": 20, "tableType": "traces",
        }]
        return panel

    # Output

    def model(self) -> dict:
        next_id = 1
        for panel in self.panels:
            for p in [panel, *panel.get("panels", [])]:
                p["id"] = next_id
                next_id += 1
        return {
            "uid": UID_PREFIX + self.uid,
            "title": self.title,
            "description": self.description,
            "tags": ["sre-toolkit", *self.tags],
            "schemaVersion": 39,
            "editable": True,
            "graphTooltip": 1,
            "timezone": "browser",
            "time": {"from": self.time_from, "to": "now"},
            "refresh": self.refresh,
            "templating": {"list": self.variables},
            "annotations": {"list": [{
                "builtIn": 1, "name": "Annotations & Alerts", "type": "dashboard", "enable": True, "hide": True,
                "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "iconColor": "rgba(0, 211, 255, 1)",
            }]},
            "links": [{
                "type": "dashboards", "title": "SRE dashboards", "tags": ["sre-toolkit"], "asDropdown": True,
                "includeVars": False, "keepTime": True, "targetBlank": False, "icon": "external link",
                "tooltip": "", "url": "",
            }],
            "panels": self.panels,
        }
