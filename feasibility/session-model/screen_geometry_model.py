"""Offline geometry analysis of declared DLS1 video frames.

A frame's shape does not establish physical panel dimensions, device rotation,
pixel aspect ratio, permitted viewport, or actual rendering behavior.
"""
from dataclasses import dataclass
from enum import Enum
from math import gcd

from protocol_information_model import ProtocolState, analyze_protocol


class Orientation(Enum):
    LANDSCAPE = "landscape"
    PORTRAIT = "portrait"
    SQUARE = "square"


@dataclass(frozen=True)
class FrameGeometry:
    width: int
    height: int

    def __post_init__(self):
        for value in (self.width, self.height):
            if type(value) is not int or not 1 <= value <= 4096:
                raise ValueError("invalid synthetic frame dimension")

    @property
    def orientation(self):
        if self.width > self.height:
            return Orientation.LANDSCAPE
        if self.width < self.height:
            return Orientation.PORTRAIT
        return Orientation.SQUARE

    @property
    def aspect_ratio(self):
        """Exact reduced pixel-count ratio; no floating-point or preset snapping."""
        factor = gcd(self.width, self.height)
        return self.width // factor, self.height // factor

    @property
    def pixel_count(self):
        return self.width * self.height


@dataclass(frozen=True)
class GeometryAnalysis:
    generation: int
    state: ProtocolState
    declared_frame: FrameGeometry | None = None
    ignored_generation: bool = False

    @property
    def source(self):
        return "synthetic-dls1"

    @property
    def physical_screen_size(self):
        return None

    @property
    def physical_orientation(self):
        return None

    @property
    def rotation_degrees(self):
        return None

    @property
    def pixel_aspect_ratio(self):
        return None

    @property
    def permitted_viewport(self):
        return None


def analyze_geometry(generation, session):
    """Read current fixture evidence without mutating or advancing the session."""
    protocol = analyze_protocol(generation, session)
    frame = None
    if protocol.state is ProtocolState.DECLARED:
        video = protocol.declared_video
        frame = FrameGeometry(video.width, video.height)
    return GeometryAnalysis(generation, protocol.state, frame,
                            protocol.ignored_generation)
