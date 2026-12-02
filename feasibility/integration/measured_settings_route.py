"""16.05: bounded LAB measurement views from completed owner windows."""
from dataclasses import dataclass
from fractions import Fraction
from applied_settings_route import AppliedSettingsRoute
from verified_settings_schema import lookup, Source, Kind
from discovery_evidence_model import Status


@dataclass(frozen=True)
class LabMeasurement:
    key: str
    value: int | Fraction
    unit: str
    source: Source
    start_ms: int
    end_ms: int
    sampled_ms: int
    scope: tuple
    @property
    def actual_measured(self):
        return None
    @property
    def physical_verified(self):
        return False


def lab_display(key,value):
    """Exact display token; no rounding or missing-to-zero coercion."""
    spec=lookup(key)
    if spec.kind not in (Kind.INTEGER,Kind.RATIONAL):
        raise ValueError("numeric observation required")
    if value is None:
        return "unknown"
    spec.validate(value)
    return "lab:"+str(value)


class MeasuredSettingsRoute(AppliedSettingsRoute):
    """Retain at most one completed scalar observation per metric.
    No frame, payload, raw telemetry or old owner handle is cached. Buffer
    close/reopen retires observations, audio retirement retires A/V skew.
    Read revalidates exact scope/current owner and evidence without mutation.
    """
    def __init__(self,**limits):
        self._measurements={}
        super().__init__(**limits)

    def close_buffer(self):
        self._measurements.clear()
        super().close_buffer()

    def stop_audio_route(self):
        self._measurements.pop("diagnostics.av_sync",None)
        super().stop_audio_route()

    def stop_audio_focus(self):
        self._measurements.pop("diagnostics.av_sync",None)
        super().stop_audio_focus()

    def _forget_source(self,source):
        self._measurements={k:v for k,v in self._measurements.items() if v.source is not source}

    def _record(self,source,values,ticket,start,end,stamp,attempt):
        self._forget_source(source)
        scope=self._request_scope(ticket,end)
        if (scope is None or self._buffer_owner is None
                or self._buffer_owner[0] is not attempt or not start<=stamp<=end):
            return
        for k,v in values.items():
            if v is None:
                continue
            spec=lookup(k)
            if spec.source is not source:
                raise RuntimeError("incorrect measurement source")
            try:
                spec.validate(v)
            except ValueError:
                continue
            self._measurements[k]=LabMeasurement(k,v,spec.unit,source,start,end,stamp,scope)

    def stop_rate_monitor(self):
        super().stop_rate_monitor()
        # A new baseline or an explicit stop retires all three frame rates.
        self._forget_source(Source.RATE_WINDOW)

    def sample_rate_window(self,ticket,requests,now_ms,stream,**evidence):
        current=self.coordinator.allowed(ticket)
        baseline=self._rate_baseline
        result=super().sample_rate_window(ticket,requests,now_ms,stream,**evidence)
        if result is not None:
            self._record(Source.RATE_WINDOW,{"video.produced_fps":result.produced_fps,
                "video.delivered_fps":result.delivered_fps,"video.presented_fps":result.presented_fps},
                ticket,result.start_ms,result.end_ms,result.end_ms,result.attempt)
        elif current and (self._rate_baseline is None or
                          self._rate_baseline is not baseline):
            self._forget_source(Source.RATE_WINDOW)
        return result

    def finish_transfer_window(self,window,ticket,requests,now_ms,stream,*,samples=(),**evidence):
        owns=window is not None and window is self._transfer_window and self.coordinator.allowed(ticket)
        if owns:
            self._forget_source(Source.TRANSFER_WINDOW)
        result=super().finish_transfer_window(window,ticket,requests,now_ms,stream,samples=samples,**evidence)
        if result is not None:
            v=result.analysis.phone_to_receiver.payload_bps
            self._record(Source.TRANSFER_WINDOW,{"performance.payload_rate":v.value if v.status is Status.PRESENT else None},
                ticket,result.request.start_ms,result.end_ms,result.end_ms,result.request.attempt)
        return result

    def finish_latency_window(self,window,ticket,requests,now_ms,stream,**evidence):
        if window is not None and window is self._timing_window and self.coordinator.allowed(ticket):
            self._forget_source(Source.LATENCY_WINDOW)
        result=super().finish_latency_window(window,ticket,requests,now_ms,stream,**evidence)
        if result is not None:
            self._record(Source.LATENCY_WINDOW,{"performance.presentation_latency":result.total.mean_ms},
                ticket,result.request.start_ms,result.end_ms,result.end_ms,result.request.attempt)
        return result

    def finish_resource_window(self,window,ticket,requests,now_ms,stream,*,telemetry=(),**evidence):
        if window is not None and window is self._resource_window and self.coordinator.allowed(ticket):
            self._forget_source(Source.RESOURCE_WINDOW)
        result=super().finish_resource_window(window,ticket,requests,now_ms,stream,telemetry=telemetry,**evidence)
        if result is not None and result.media_ready:
            s=result.supplemental
            t=result.phone.thermal_status
            self._record(Source.RESOURCE_WINDOW,{
                "performance.cpu":None if s is None else s.cpu_permille,
                "performance.memory":None if s is None else s.process_memory_bytes,
                "performance.power":None if s is None else s.device_power_mw,
                "performance.thermal":t.value if t.status is Status.PRESENT else None},
                ticket,result.request.start_ms,result.end_ms,result.phone.resource_sample_ms,result.request.attempt)
        return result

    def observe_av_sync(self,sample,ticket,requests,now_ms,stream,**evidence):
        # Do not allow an obsolete frame to drive the current media check.
        if getattr(sample,"frame",None) is not self._presentation or self._presentation is None:
            return None
        result=super().observe_av_sync(sample,ticket,requests,now_ms,stream,**evidence)
        if result is not None:
            self._record(Source.AV_SYNC,{"diagnostics.av_sync":result.skew_ms},ticket,
                sample.reference_ms,result.observed_ms,result.observed_ms,sample.frame.attempt)
        return result

    def read_lab_measurement(self,key,ticket,now_ms,requests=(),stream="fixture",**evidence):
        spec=lookup(key)
        if not self._request_clock(now_ms):
            return None
        value=self._measurements.get(key)
        if value is None or value.scope!=self._request_scope(ticket,now_ms):
            return None
        age=spec.max_age_ms
        if spec.source is Source.RESOURCE_WINDOW:
            bound=evidence.get("max_resource_age_ms")
            if type(bound) is not int or bound<0:
                return None
            age=min(age,bound)
        if not 0<=now_ms-value.sampled_ms<=age:
            return None
        if self._buffer_owner is None or self._buffer_owner is not self._active_encoder:
            return None
        if not self._display_values(ticket,requests,now_ms,stream,**evidence):
            return None
        if spec.source is Source.AV_SYNC:
            focus=self._focus
            if (focus is None or now_ms>=focus.expires_ms or self.audio_interrupted
                    or not self._audio_values(ticket,now_ms)):
                return None
        return value
