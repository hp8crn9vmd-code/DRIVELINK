"""08.06: explicit codec preference over exact eligible LAB candidates."""
from dataclasses import dataclass, field
from enum import Enum

from configuration_candidate_model import VideoCandidate
from screen_identity_model import validate_generation
from video_codec_model import Implementation, Request, token
from video_rate_selection_model import RateState, select_video_rate


class CodecSelectionState(Enum):
    PREFERRED = "lab-preferred-codec"
    NO_RATE = "no-preferred-rate"
    POLICY_MISSING = "codec-policy-missing"
    POLICY_CONFLICT = "codec-policy-conflict"
    NO_ELIGIBLE_CODEC = "no-eligible-codec"


@dataclass(frozen=True)
class CodecPolicy:
    generation: int
    stream: str = field(repr=False)
    mime_order: tuple
    implementation_order: tuple

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        if type(self.mime_order) is not tuple or not 1 <= len(self.mime_order) <= 32:
            raise ValueError("invalid MIME policy")
        for mime in self.mime_order:
            Request(mime,1,1,1,1)
        if len(set(self.mime_order)) != len(self.mime_order):
            raise ValueError("duplicate MIME policy entry")
        if (type(self.implementation_order) is not tuple
                or not 1 <= len(self.implementation_order) <= 3
                or any(type(x) is not Implementation or x is Implementation.CONFLICT
                       for x in self.implementation_order)
                or len(set(self.implementation_order)) != len(self.implementation_order)):
            raise ValueError("invalid implementation policy")


@dataclass(frozen=True)
class CodecSelection:
    generation: int
    rates: object
    state: CodecSelectionState
    ranked_candidates: tuple
    preferred_candidate: VideoCandidate | None
    ignored_policies: int

    @property
    def selected_configuration(self):
        return None

    @property
    def activation_authorized(self):
        return False


def select_codec(generation, requests, now_ms, stream, *, codec_policies=(), **evidence):
    """Require explicit scoped codec allowlists/preferences; no name heuristics.

    Rank by reported implementation preference, then MIME preference; exact
    ties use canonical encoder name and optional profile/level identifiers.
    Identifier ordering is deterministic, not a claim of superior quality.
    No other rate pair or geometry is invented or silently substituted.
    """
    validate_generation(generation)
    token(stream)
    if (type(codec_policies) is not tuple or len(codec_policies)>32
            or any(type(p) is not CodecPolicy for p in codec_policies)):
        raise ValueError("invalid codec policies")
    rates=select_video_rate(generation,requests,now_ms,stream,**evidence)
    scoped=tuple(p for p in codec_policies if p.generation==generation and p.stream==stream)
    policies=set(scoped)
    ranked=()
    preferred=None
    if rates.state is not RateState.PREFERRED:
        state=CodecSelectionState.NO_RATE
    elif not policies:
        state=CodecSelectionState.POLICY_MISSING
    elif len(policies)>1:
        state=CodecSelectionState.POLICY_CONFLICT
    else:
        p=next(iter(policies))
        eligible=tuple(c for c in rates.retained_candidates
                       if c.request.mime in p.mime_order
                       and c.implementation in p.implementation_order)
        def rank(c):
            q=c.request
            return (p.implementation_order.index(c.implementation),
                    p.mime_order.index(q.mime),c.encoder,
                    q.profile if q.profile is not None else 0,
                    q.level if q.level is not None else 0)
        ranked=tuple(sorted(eligible,key=rank))
        if ranked:
            preferred=ranked[0]
            state=CodecSelectionState.PREFERRED
        else:
            state=CodecSelectionState.NO_ELIGIBLE_CODEC
    return CodecSelection(generation,rates,state,ranked,preferred,len(codec_policies)-len(scoped))
