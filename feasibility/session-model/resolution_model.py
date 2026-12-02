"""07.03: bounded exact resolution evidence, offline LAB only."""
from dataclasses import dataclass
from math import gcd

from screen_identity_model import validate_generation
from screen_geometry_model import Orientation
from video_codec_model import Request, CodecSnapshot, analyze_codecs, Verdict

MAX_RESOLUTIONS = 64


@dataclass(frozen=True, order=True)
class Resolution:
    width: int
    height: int

    def __post_init__(self):
        for v in (self.width, self.height):
            if type(v) is not int or not 1 <= v <= 16384:
                raise ValueError("invalid LAB resolution")

    @property
    def orientation(self):
        if self.width == self.height:
            return Orientation.SQUARE
        return Orientation.LANDSCAPE if self.width > self.height else Orientation.PORTRAIT

    @property
    def aspect_ratio(self):
        d = gcd(self.width, self.height)
        return self.width // d, self.height // d


@dataclass(frozen=True)
class ReceiverResolutionReport:
    generation: int
    resolutions: tuple | None = None

    def __post_init__(self):
        validate_generation(self.generation)
        if self.resolutions is not None and (
            type(self.resolutions) is not tuple or len(self.resolutions) > MAX_RESOLUTIONS
            or any(type(v) is not Resolution for v in self.resolutions)
        ):
            raise ValueError("invalid receiver resolution fixture")


@dataclass(frozen=True)
class ResolutionEvidence:
    request: Request
    geometry: Resolution
    codec_assessments: tuple
    receiver_declared: bool | None
    receiver_conflict: bool

    @property
    def declared_encoder_candidates(self):
        return tuple(a.canonical_name for a in self.codec_assessments
                     if a.verdict is Verdict.CANDIDATE)


@dataclass(frozen=True)
class ResolutionAnalysis:
    generation: int
    entries: tuple
    ignored_receiver_reports: int
    ignored_codec_generation: bool

    @property
    def activation_authorized(self):
        return False

    @property
    def hardware_verified(self):
        return False


def analyze_resolutions(generation, requests, codecs=None, receiver_reports=()):
    """Keep exact format queries and independent receiver declarations separate.

    No rotation inference, Cartesian expansion, common-mode selection or
    physical panel identification. Missing declaration is not a rejection.
    An explicitly provided receiver set is a bounded complete fixture list.
    """
    validate_generation(generation)
    if (type(requests) is not tuple or len(requests) > MAX_RESOLUTIONS
            or any(type(q) is not Request for q in requests)):
        raise ValueError("invalid resolution queries")
    if codecs is not None and type(codecs) is not CodecSnapshot:
        raise ValueError("invalid codec snapshot")
    if (type(receiver_reports) is not tuple or len(receiver_reports) > MAX_RESOLUTIONS
            or any(type(r) is not ReceiverResolutionReport for r in receiver_reports)):
        raise ValueError("invalid receiver reports")
    current = tuple(r for r in receiver_reports if r.generation == generation)
    sets = {frozenset(r.resolutions) for r in current if r.resolutions is not None}
    conflict = len(sets) > 1
    declared = next(iter(sets)) if len(sets) == 1 else None
    entries = []
    # Preserve explicit request order and exact format; deduplicate only identical queries.
    for q in dict.fromkeys(requests):
        geometry = Resolution(q.width, q.height)
        result = analyze_codecs(generation, q, codecs)
        entries.append(ResolutionEvidence(q, geometry, result.assessments,
                                          None if declared is None else geometry in declared,
                                          conflict))
    return ResolutionAnalysis(generation, tuple(entries), len(receiver_reports)-len(current),
                              codecs is not None and codecs.generation != generation)
