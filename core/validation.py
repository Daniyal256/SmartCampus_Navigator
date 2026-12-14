"""Real-data preparation audit: diagnostics, not a claim of surveyed accuracy."""

from dataclasses import asdict, dataclass
import math

from .alignment import ModelAlignment
from .coordinates import geographic_to_local, node_position
from .data_loader import validate
from .errors import DatasetError


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    message: str
    entity_id: str = ""


@dataclass
class DatasetReport:
    campus_id: str
    status: str
    issues: list
    statistics: dict
    readiness_issues: list

    @property
    def passes_checks(self):
        return not any(issue.severity == "error" for issue in self.issues)

    def to_dict(self):
        result = asdict(self)
        result["passes_checks"] = self.passes_checks
        return result


def audit_campus(campus, *, coordinate_tolerance_m=1.0, alignment_tolerance=0.25):
    """Check the unfiltered graph and optional geographic/model references.

    Coordinate tolerance is in graph metres; alignment tolerance is in model
    units. Reports never modify positions/weights or silently repair a dataset.
    Assignment minimums are reported separately from data-quality errors.
    """
    for tolerance in (coordinate_tolerance_m, alignment_tolerance):
        if type(tolerance) not in (int, float) or not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("Audit tolerances must be finite nonnegative numbers")
    data = campus.data
    report = DatasetReport(data.get("campus_id", ""), data.get("status", ""), [], {}, [])

    def issue(severity, code, message, entity=""):
        report.issues.append(ValidationIssue(severity, code, message, entity))

    try:
        validate(data)
    except DatasetError as error:
        issue("error", "invalid_dataset", str(error))
        return report
    nodes = campus.nodes
    components = campus.connected_components()
    report.readiness_issues = campus.readiness_issues()
    report.statistics.update(locations=len(nodes), connections=len(data["edges"]),
                             queries=len(data["queries"]), components=len(components))
    if data["status"] != "collected":
        issue("warning", "unverified_dataset", "Template/synthetic data is not verified campus evidence")
    if not nodes:
        issue("warning", "empty_dataset", "Add measured locations before evaluating alignment")
    elif len(components) > 1:
        issue("error", "disconnected_graph", f"Unfiltered graph has {len(components)} components; verify missing walkways")
    for component in components:
        for query in data["queries"]:
            if query["start"] in component and query["goal"] not in component:
                issue("warning", "unreachable_query", "Query endpoints are in different components", query["id"])

    positions = {key: node_position(node) for key, node in nodes.items()}
    coincident = {}
    for key, position in positions.items():
        if position in coincident:
            issue("warning", "coincident_nodes", f"Shares exact 3D coordinates with {coincident[position]}; verify IDs/entrances", key)
        coincident[position] = key
        node = nodes[key]
        if node.get("floor", 0) != 0 and "elevation_m" not in node:
            issue("error", "missing_elevation", "Nonzero floors need explicit metric elevation", key)
    for edge in data["edges"]:
        a, b = nodes[edge["from"]], nodes[edge["to"]]
        if ("floor" in a and "floor" in b and a["floor"] != b["floor"]
                and a.get("building_id") == b.get("building_id")):
            if abs(node_position(a)[2] - node_position(b)[2]) < 1e-6:
                issue("error", "floor_elevation_conflict", "Different floors share an elevation; verify vertical measurements", edge["id"])
            kind = edge.get("connection_type", "stairs" if edge["stairs"] else "walkway")
            if kind not in ("stairs", "ramp", "elevator"):
                issue("error", "missing_vertical_connection", "Floor transition needs explicit stairs, ramp or elevator type", edge["id"])

    geographic_residuals = []
    for key, node in nodes.items():
        if "latitude" not in node and "longitude" not in node:
            continue
        try:
            if "origin" not in data:
                geographic_to_local(node["latitude"], node["longitude"],
                                    origin_latitude=node["latitude"], origin_longitude=node["longitude"])
                issue("warning", "missing_origin", "Geographic reference cannot be compared without a shared origin", key)
                continue
            expected = geographic_to_local(node["latitude"], node["longitude"],
                origin_latitude=data["origin"]["latitude"], origin_longitude=data["origin"]["longitude"])
            residual = math.dist(positions[key][:2], expected[:2])
            if not math.isfinite(residual):
                raise ValueError("Nonfinite geographic residual")
            geographic_residuals.append(residual)
            if residual > coordinate_tolerance_m:
                issue("error", "coordinate_mismatch", f"Local/geographic horizontal residual {residual:.3f} m exceeds {coordinate_tolerance_m:g} m", key)
        except (KeyError, TypeError, ValueError) as error:
            issue("error", "invalid_geographic_reference", str(error), key)
    report.statistics.update(geographic_points_checked=len(geographic_residuals),
                             max_geographic_residual_m=max(geographic_residuals, default=None))
    if not geographic_residuals:
        issue("warning", "geographic_alignment_unchecked", "No geographic/local control points were compared")

    metadata = data.get("model_alignment")
    residuals, anchor_positions = [], []
    if metadata is None:
        issue("warning", "model_alignment_unchecked", "No explicit graph-to-model alignment and anchors supplied")
    else:
        transform = ModelAlignment.from_metadata(metadata)
        if transform.scale != 1:
            issue("warning", "model_scale_review", "Non-unit model scale: verify mesh units; graph distances stay in metres")
        for anchor in metadata.get("anchors", []):
            key = anchor["node_id"]
            if key not in nodes:
                issue("error", "unknown_alignment_node", "Anchor references an unknown node", key)
                continue
            anchor_positions.append(positions[key])
            try:
                residual = math.dist(transform.to_model(positions[key]), anchor["model_position"])
                if not math.isfinite(residual):
                    raise ValueError("Nonfinite alignment residual")
            except ValueError as error:
                issue("error", "invalid_model_transform", str(error), key)
                continue
            residuals.append(residual)
            if residual > alignment_tolerance:
                issue("error", "model_alignment_mismatch", f"Anchor residual {residual:.3f} model units exceeds {alignment_tolerance:g}", key)
        noncollinear = False
        if len(anchor_positions) >= 3:
            x0, y0, _ = anchor_positions[0]
            for x1, y1, _ in anchor_positions[1:]:
                for x2, y2, _ in anchor_positions[2:]:
                    if abs((x1-x0)*(y2-y0)-(y1-y0)*(x2-x0)) > 1e-6:
                        noncollinear = True
        if not noncollinear:
            issue("warning", "alignment_anchor_coverage", "Use at least three non-collinear horizontal control points")
        if len({point[2] for point in anchor_positions}) < 2:
            issue("warning", "alignment_vertical_unchecked", "Use control points at different elevations to check the model's vertical axis")
    report.statistics.update(model_anchors_checked=len(residuals), max_model_residual=max(residuals, default=None))
    return report
