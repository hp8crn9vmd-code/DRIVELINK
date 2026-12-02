"""12.06: exact display-quality fallback advice; never apply a plan."""
from dataclasses import dataclass, replace
from enum import Enum

from dynamic_bitrate_route import DynamicBitrateRoute, Advice, BitrateAdvice
from display_pipeline_model import assess_pipeline, PipelineState
from viewport_model import Layout


class QualityStep(Enum):
    BITRATE = "lower-bitrate"
    FRAME_RATE = "lower-frame-rate"
    RESOLUTION = "lower-resolution"


@dataclass(frozen=True)
class QualityAdvice(BitrateAdvice):
    step: QualityStep | None = None
    proposed_layout: Layout | None = None

    @property
    def requires_fresh_media_setup(self):
        return self.proposed is not None

    @property
    def logical_geometry_changed(self):
        return (self.proposed is not None and
                (self.current.request.width,self.current.request.height) !=
                (self.proposed.request.width,self.proposed.request.height))


class DynamicQualityRoute(DynamicBitrateRoute):
    """Prefer bitrate, then same-resolution FPS, then same-aspect lower raster.

    Only evaluate existing exact query modes in the currently granted area.
    Preserve codec/profile/level, encoder, implementation, DPI, rotation,
    viewport and content rect. Never increase FPS, bitrate or dimensions.
    A lower raster changes logical touch coordinates and requires fresh setup.
    No actual optimization/application or assumed performance improvement.
    """
    def finish_optimization(self, window, ticket, requests, now_ms, stream, *,
                            samples=(), telemetry=(), **evidence):
        base = super().finish_optimization(window,ticket,requests,now_ms,stream,
            samples=samples,telemetry=telemetry,**evidence)
        if base is None:
            return None
        def wrap(step=None,layout=None):
            return QualityAdvice(base.state,base.current,base.proposed,base.reasons,step,layout)
        if base.state is Advice.LOWER:
            return wrap(QualityStep.BITRATE,self._buffer_owner[1][1].layout)
        if base.state is not Advice.NO_CANDIDATE:
            return wrap()
        if not self._check(ticket,requests,now_ms,stream,**evidence):
            return QualityAdvice(Advice.BLOCKED,base.current,reasons=base.reasons)
        current=base.current
        q=current.request
        layout=self._buffer_owner[1][1].layout
        candidates=[]
        for candidate in set(requests):
            if (candidate.width>q.width or candidate.height>q.height
                    or candidate.fps>q.fps or candidate.bitrate>q.bitrate
                    or candidate.width*q.height!=candidate.height*q.width
                    or replace(candidate,width=q.width,height=q.height,
                               fps=q.fps,bitrate=q.bitrate)!=q):
                continue
            same_size=(candidate.width,candidate.height)==(q.width,q.height)
            if same_size and candidate.fps>=q.fps:
                continue
            step=QualityStep.FRAME_RATE if same_size else QualityStep.RESOLUTION
            candidates.append((step,candidate))
        # Deterministic, explicit provisional preference; not a measured optimum.
        candidates.sort(key=lambda pair: (pair[0] is QualityStep.RESOLUTION,
            -pair[1].width*pair[1].height,-pair[1].fps,-pair[1].bitrate))
        for step,candidate in candidates:
            result=assess_pipeline(self.coordinator,self._owner._grant,
                self._owner._display,(candidate,),now_ms,stream,**evidence)
            new=result.layout
            if (result.state not in (PipelineState.NEEDS_TRIAL,PipelineState.READY)
                    or result.configuration!=replace(current,request=candidate)
                    or new is None or new.viewport!=layout.viewport
                    or new.content!=layout.content or new.rotation!=layout.rotation
                    or (step is QualityStep.FRAME_RATE and new!=layout)):
                continue
            return QualityAdvice(Advice.LOWER,current,result.configuration,
                                 base.reasons,step,new)
        return wrap()
