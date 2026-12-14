"""Explicit graph-to-model transform; search coordinates are never rewritten."""

from dataclasses import dataclass
import math

from .errors import DatasetError


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _point(point):
    return isinstance(point, (list, tuple)) and len(point) == 3 and all(_finite(v) for v in point)


@dataclass(frozen=True)
class ModelAlignment:
    """Uniform positive scale, Z-axis rotation, then model-space translation.

    Both frames are Z-up. Use scale=1 for a metre-scaled Blender export. Scale
    is explicit so legacy model-unit corrections can be reviewed, not guessed.
    """

    scale: float = 1.0
    rotation_deg: float = 0.0
    translation: tuple = (0.0, 0.0, 0.0)

    def __post_init__(self):
        if not _finite(self.scale) or self.scale <= 0:
            raise DatasetError("model_alignment.scale must be positive and finite")
        if not _finite(self.rotation_deg) or not _point(self.translation):
            raise DatasetError("model_alignment needs a finite rotation and three translation coordinates")
        object.__setattr__(self, "translation", tuple(self.translation))

    @classmethod
    def from_metadata(cls, metadata):
        if not isinstance(metadata, dict):
            raise DatasetError("model_alignment must be an object")
        unknown = set(metadata) - {"scale", "rotation_deg", "translation", "anchors"}
        if unknown:
            raise DatasetError(f"Unknown model_alignment fields: {sorted(unknown)}")
        alignment = cls(metadata.get("scale", 1.0), metadata.get("rotation_deg", 0.0),
                        metadata.get("translation", (0, 0, 0)))
        anchors = metadata.get("anchors", [])
        if not isinstance(anchors, list):
            raise DatasetError("model_alignment.anchors must be a list")
        seen = set()
        for anchor in anchors:
            if not isinstance(anchor, dict) or not isinstance(anchor.get("node_id"), str) or not anchor["node_id"].strip():
                raise DatasetError("Each alignment anchor needs a node_id")
            if anchor["node_id"] in seen or not _point(anchor.get("model_position")):
                raise DatasetError("Alignment anchors need unique node IDs and finite 3D model_position values")
            seen.add(anchor["node_id"])
        return alignment

    def to_model(self, position):
        if not _point(position):
            raise ValueError("Expected a finite local (x, y, z) position")
        x, y, z = position
        angle = math.radians(self.rotation_deg)
        c, s = math.cos(angle), math.sin(angle)
        tx, ty, tz = self.translation
        result = (self.scale * (c*x-s*y) + tx, self.scale * (s*x+c*y) + ty, self.scale*z + tz)
        if not _point(result):
            raise ValueError("Transform produced nonfinite model coordinates")
        return result

    def to_local(self, position):
        if not _point(position):
            raise ValueError("Expected a finite model (x, y, z) position")
        x, y, z = ((v-t)/self.scale for v, t in zip(position, self.translation))
        angle = math.radians(self.rotation_deg)
        c, s = math.cos(angle), math.sin(angle)
        result = c*x+s*y, -s*x+c*y, z
        if not _point(result):
            raise ValueError("Transform produced nonfinite local coordinates")
        return result
