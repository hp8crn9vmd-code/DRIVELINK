"""16.01: immutable, typed settings catalogue. Schema only, no runtime control."""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from types import MappingProxyType

from resolution_model import Resolution
from media_capability_model import AudioMode
from video_codec_model import bounded

SCHEMA_VERSION=1
MAX_TIME=(1<<63)-1


class Group(Enum):
    CONNECTION="connection"
    DISPLAY="display"
    VIDEO="video"
    AUDIO="audio"
    TOUCH="touch"
    PERFORMANCE="performance"
    RECOVERY="recovery"
    DIAGNOSTICS="diagnostics"


class Role(Enum):
    REQUEST="request-candidate"
    FIXED="fixed-policy"
    READ_ONLY="read-only"


class Kind(Enum):
    BOOL="boolean"
    INTEGER="integer"
    RATIONAL="rational"
    CHOICE="choice"
    RESOLUTION="resolution"
    AUDIO_MODE="audio-mode"


class SettingMode(Enum):
    AUTO="auto"
    MANUAL="manual"
    SAFE="safe"


class Source(Enum):
    PROJECT_POLICY="project-policy"
    USB_SESSION="usb-session"
    CONFIGURATION="configuration-plan"
    DISPLAY_OWNER="display-owner"
    AUDIO_ROUTE="audio-route"
    INPUT_OWNER="input-owner"
    RATE_WINDOW="frame-rate-window"
    TRANSFER_WINDOW="transfer-window"
    LATENCY_WINDOW="latency-window"
    AV_SYNC="av-sync"
    RESOURCE_WINDOW="resource-window"
    BUFFER_OWNER="buffer-owner"
    RECOVERY_OWNER="recovery-owner"
    RESOURCE_CENSUS="resource-census"
    OPTIMIZATION="optimization-policy"


@dataclass(frozen=True)
class SettingSpec:
    key: str
    group: Group
    role: Role
    kind: Kind
    unit: str
    source: Source
    max_age_ms: int
    lower: int | None=None
    upper: int | None=None
    choices: tuple=()

    def validate(self,value):
        """Validate schema only. Never return a support or activation verdict."""
        if self.kind is Kind.BOOL:
            if type(value) is not bool:
                raise ValueError("explicit boolean required")
        elif self.kind is Kind.INTEGER:
            bounded(value,self.lower,self.upper)
        elif self.kind is Kind.RATIONAL:
            if (type(value) is not Fraction or
                    not 1<=value.denominator<=MAX_TIME or
                    abs(value.numerator)>MAX_TIME or
                    not self.lower<=value<=self.upper):
                raise ValueError("bounded exact rational required")
        elif self.kind is Kind.CHOICE:
            if not any(type(value) is type(v) and value==v for v in self.choices):
                raise ValueError("unknown choice")
        elif self.kind is Kind.RESOLUTION:
            if type(value) is not Resolution:
                raise ValueError("explicit resolution required")
        elif self.kind is Kind.AUDIO_MODE:
            if type(value) is not AudioMode:
                raise ValueError("explicit audio mode required")
        else:
            raise ValueError("unknown setting kind")
        return value

    @property
    def runtime_control_verified(self):
        return False


def spec(key,group,role,kind,unit,source,age,lower=None,upper=None,choices=()):
    return SettingSpec(key,group,role,kind,unit,source,age,lower,upper,choices)


G,R,K,S=Group,Role,Kind,Source
# Bounds are schema limits, NOT independent selectable supported values.
# Evidence ages are provisional upper ceilings; source-specific lifetimes,
# current exact scope and joint capability validation must also be enforced.
SPECS=(
    spec("connection.transport",G.CONNECTION,R.FIXED,K.CHOICE,"transport",S.PROJECT_POLICY,0,choices=("usb",)),
    spec("connection.attached",G.CONNECTION,R.READ_ONLY,K.BOOL,"boolean",S.USB_SESSION,1000),
    spec("display.mode",G.DISPLAY,R.FIXED,K.CHOICE,"mode",S.PROJECT_POLICY,0,choices=("shared",)),
    spec("display.resolution",G.DISPLAY,R.REQUEST,K.RESOLUTION,"px",S.CONFIGURATION,1000),
    spec("display.dpi",G.DISPLAY,R.REQUEST,K.INTEGER,"dpi",S.CONFIGURATION,1000,1,10000),
    spec("display.rotation",G.DISPLAY,R.REQUEST,K.CHOICE,"degrees",S.CONFIGURATION,1000,choices=(0,90,180,270)),
    spec("display.viewport",G.DISPLAY,R.READ_ONLY,K.RESOLUTION,"px",S.DISPLAY_OWNER,1000),
    spec("video.mime",G.VIDEO,R.REQUEST,K.CHOICE,"mime",S.CONFIGURATION,1000,choices=("video/avc","video/hevc")),
    spec("video.target_fps",G.VIDEO,R.REQUEST,K.INTEGER,"frames/s",S.CONFIGURATION,1000,1,240),
    spec("video.target_bitrate",G.VIDEO,R.REQUEST,K.INTEGER,"bit/s",S.CONFIGURATION,1000,1,(1<<31)-1),
    spec("video.produced_fps",G.VIDEO,R.READ_ONLY,K.RATIONAL,"frames/s",S.RATE_WINDOW,1000,0,MAX_TIME),
    spec("video.delivered_fps",G.VIDEO,R.READ_ONLY,K.RATIONAL,"frames/s",S.RATE_WINDOW,1000,0,MAX_TIME),
    spec("video.presented_fps",G.VIDEO,R.READ_ONLY,K.RATIONAL,"frames/s",S.RATE_WINDOW,1000,0,MAX_TIME),
    spec("video.dropped_frames",G.VIDEO,R.READ_ONLY,K.INTEGER,"frames",S.BUFFER_OWNER,1000,0,MAX_TIME),
    spec("audio.mode",G.AUDIO,R.REQUEST,K.AUDIO_MODE,"pcm-mode",S.AUDIO_ROUTE,1000),
    spec("audio.direction",G.AUDIO,R.REQUEST,K.CHOICE,"direction",S.AUDIO_ROUTE,1000,choices=("phone-to-receiver","receiver-to-phone")),
    spec("touch.mapping_ready",G.TOUCH,R.READ_ONLY,K.BOOL,"boolean",S.INPUT_OWNER,1000),
    spec("performance.mode",G.PERFORMANCE,R.REQUEST,K.CHOICE,"mode",S.OPTIMIZATION,1000,choices=tuple(SettingMode)),
    spec("performance.payload_rate",G.PERFORMANCE,R.READ_ONLY,K.RATIONAL,"bit/s",S.TRANSFER_WINDOW,1000,0,MAX_TIME),
    spec("performance.presentation_latency",G.PERFORMANCE,R.READ_ONLY,K.RATIONAL,"ms",S.LATENCY_WINDOW,1000,0,MAX_TIME),
    spec("performance.cpu",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"permille",S.RESOURCE_WINDOW,1000,0,1000),
    spec("performance.memory",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"bytes",S.RESOURCE_WINDOW,1000,0,MAX_TIME),
    spec("performance.thermal",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"android-thermal-status",S.RESOURCE_WINDOW,1000,0,6),
    spec("performance.power",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"mW",S.RESOURCE_WINDOW,1000,0,1000000),
    spec("performance.buffer_frames",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"frames",S.BUFFER_OWNER,1000,0,8),
    spec("performance.buffer_bytes",G.PERFORMANCE,R.READ_ONLY,K.INTEGER,"bytes",S.BUFFER_OWNER,1000,0,8*1024*1024),
    spec("recovery.app_hint_ttl",G.RECOVERY,R.REQUEST,K.INTEGER,"ms",S.RECOVERY_OWNER,1000,1,600000),
    spec("recovery.hint_present",G.RECOVERY,R.READ_ONLY,K.BOOL,"boolean",S.RECOVERY_OWNER,1000),
    spec("diagnostics.live_slots",G.DIAGNOSTICS,R.READ_ONLY,K.INTEGER,"slots",S.RESOURCE_CENSUS,1000,0,MAX_TIME),
    spec("diagnostics.av_sync",G.DIAGNOSTICS,R.READ_ONLY,K.INTEGER,"ms",S.AV_SYNC,1000,-MAX_TIME,MAX_TIME),
)
REGISTRY=MappingProxyType({s.key:s for s in SPECS})
if len(REGISTRY)!=len(SPECS):
    raise RuntimeError("duplicate setting identifier")


def lookup(key):
    if type(key) is not str or key not in REGISTRY:
        raise ValueError("unknown setting identifier")
    return REGISTRY[key]


def validate_request(key,value):
    """Request candidate only; binding/acknowledgement is a later task."""
    s=lookup(key)
    if s.role is not Role.REQUEST:
        raise ValueError("not a configurable candidate")
    return s.validate(value)


def catalog(group=None):
    if group is not None and type(group) is not Group:
        raise ValueError("explicit settings group required")
    return tuple(s for s in SPECS if group is None or s.group is group)
