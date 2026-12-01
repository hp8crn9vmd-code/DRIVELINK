"""Offline screen identity evidence model. No USB, Android or CarLife access.

Identifiers are opaque, session-scoped fixture values, not verified hardware IDs.
No logging, storage, automatic profile selection, or cross-session correlation.
"""
from dataclasses import dataclass, field
from enum import Enum

MAX_GENERATION = (1 << 63) - 1
MAX_OBSERVATIONS = 32
MAX_IDENTIFIER_LENGTH = 128


class Source(Enum):
    USB_ACCESSORY = "usb-accessory"
    RECEIVER = "receiver"
    SCREEN_DESCRIPTOR = "screen-descriptor"
    RECEIVER_SCREEN_CLAIM = "receiver-screen-claim"


class Resolution(Enum):
    UNKNOWN = "unknown"
    CANDIDATE = "candidate"
    CONFLICT = "conflict"


SCREEN_SOURCES = (Source.SCREEN_DESCRIPTOR, Source.RECEIVER_SCREEN_CLAIM)


def validate_generation(value):
    if type(value) is not int or not 1 <= value <= MAX_GENERATION:
        raise ValueError("invalid generation")


@dataclass(frozen=True)
class Observation:
    generation: int
    source: Source
    identifier: str = field(repr=False)

    def __post_init__(self):
        validate_generation(self.generation)
        if type(self.source) is not Source:
            raise ValueError("invalid source")
        if (type(self.identifier) is not str
                or not 1 <= len(self.identifier) <= MAX_IDENTIFIER_LENGTH
                or not all(33 <= ord(c) <= 126 for c in self.identifier)):
            raise ValueError("invalid fixture identifier")


@dataclass(frozen=True)
class IdentityResult:
    generation: int
    resolution: Resolution
    screen_candidates: tuple = field(repr=False)
    endpoint_candidates: tuple = field(repr=False)
    conflicting_sources: tuple
    ignored_stale: int


def resolve_identity(generation, observations):
    """Resolve bounded, already-tagged fixture observations for one generation.

    Distinct sources are distinct namespaces. A candidate is unverified;
    even identical text in two namespaces does not establish equivalence.
    """
    validate_generation(generation)
    if type(observations) is not tuple or len(observations) > MAX_OBSERVATIONS:
        raise ValueError("invalid observation batch")
    values = {source: set() for source in Source}
    stale = 0
    for item in observations:
        if type(item) is not Observation:
            raise ValueError("invalid observation")
        if item.generation != generation:
            stale += 1
            continue
        values[item.source].add(item.identifier)
    conflicts = tuple(source for source in Source if len(values[source]) > 1)
    screens = tuple((source, next(iter(values[source]))) for source in SCREEN_SOURCES
                    if len(values[source]) == 1)
    endpoints = tuple((source, next(iter(values[source]))) for source in Source
                      if source not in SCREEN_SOURCES and len(values[source]) == 1)
    if conflicts:
        state = Resolution.CONFLICT
        screens = ()  # fail closed; never select an identity across contradictory evidence
    elif screens:
        state = Resolution.CANDIDATE
    else:
        state = Resolution.UNKNOWN
    return IdentityResult(generation, state, screens, endpoints, conflicts, stale)
