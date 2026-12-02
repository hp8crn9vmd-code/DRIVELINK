"""08.05: exact FPS/bitrate preference under explicit scoped LAB policy."""
from dataclasses import dataclass, field
from enum import Enum

from display_scaling_selection_model import DisplayState, select_display
from screen_identity_model import validate_generation
from video_codec_model import bounded, token

MAX_BPS = (1 << 31) - 1


class RateState(Enum):
    PREFERRED = "lab-preferred-rate"
    NO_DISPLAY = "no-preferred-display"
    POLICY_MISSING = "rate-policy-missing"
    POLICY_CONFLICT = "rate-policy-conflict"
    NO_ELIGIBLE_RATE = "no-eligible-rate"


@dataclass(frozen=True)
class RatePolicy:
    generation: int
    stream: str = field(repr=False)
    min_fps: int
    target_fps: int
    min_video_bps: int
    target_video_bps: int
    video_budget_bps: int

    def __post_init__(self):
        validate_generation(self.generation)
        token(self.stream)
        bounded(self.min_fps,1,240)
        bounded(self.target_fps,self.min_fps,240)
        bounded(self.min_video_bps,1,MAX_BPS)
        bounded(self.target_video_bps,self.min_video_bps,MAX_BPS)
        bounded(self.video_budget_bps,1,MAX_BPS)


@dataclass(frozen=True)
class RateSelection:
    generation: int
    display: object
    state: RateState
    preferred_fps: int | None
    preferred_video_bps: int | None
    retained_candidates: tuple
    eligible_pairs: tuple
    ignored_policies: int

    @property
    def activation_authorized(self):
        return False

    @property
    def selected_configuration(self):
        return None


def select_video_rate(generation, requests, now_ms, stream, *, rate_policies=(), **evidence):
    """Recompute display gates and rank only existing exact eligible pairs.

    Policy supplies a video-only budget, not an inferred USB capacity. Target
    FPS/bitrate are ceilings; minimums are explicit. Prefer highest FPS first,
    then highest video bitrate within the ceilings and budget. Keep all exact
    codec/profile/level variants at the chosen pair. No quality equivalence,
    sustainable-performance claim, synthetic new modes or runtime application.
    """
    validate_generation(generation)
    token(stream)
    if (type(rate_policies) is not tuple or len(rate_policies)>32
            or any(type(p) is not RatePolicy for p in rate_policies)):
        raise ValueError("invalid rate policy reports")
    display=select_display(generation,requests,now_ms,stream,**evidence)
    scoped=tuple(p for p in rate_policies if p.generation==generation and p.stream==stream)
    policies=set(scoped)
    pairs=()
    retained=()
    fps=bps=None
    if display.state is not DisplayState.PREFERRED:
        state=RateState.NO_DISPLAY
    elif not policies:
        state=RateState.POLICY_MISSING
    elif len(policies)>1:
        state=RateState.POLICY_CONFLICT
    else:
        p=next(iter(policies))
        candidates=tuple(v for v in display.resolution.retained_candidates
            if p.min_fps<=v.request.fps<=p.target_fps
            and p.min_video_bps<=v.request.bitrate<=min(p.target_video_bps,p.video_budget_bps))
        pairs=tuple(sorted({(v.request.fps,v.request.bitrate) for v in candidates},reverse=True))
        if pairs:
            fps,bps=pairs[0]
            retained=tuple(v for v in candidates if (v.request.fps,v.request.bitrate)==(fps,bps))
            state=RateState.PREFERRED
        else:
            state=RateState.NO_ELIGIBLE_RATE
    return RateSelection(generation,display,state,fps,bps,retained,pairs,len(rate_policies)-len(scoped))
