"""14.06: scoped assistant voice eligibility and one-shot command advice, LAB."""
from dataclasses import dataclass
from enum import Enum

from maps_integration_route import MapsIntegrationRoute
from application_management_route import AppFixtureReceipt, AppConditions
from audio_priority_route import AudioPurpose, FocusLease
from microphone_management_route import MicFixture
from policy import App, Action, Motion
from voice_confirmation import normalize
from video_codec_model import bounded

MAX_TIME=(1<<63)-1


class AssistantProvider(Enum):
    GOOGLE="google-assistant-declared"
    OTHER="other-assistant"
    UNKNOWN="unknown"


@dataclass(frozen=True)
class AssistantEvidence:
    application: AppFixtureReceipt
    provider: AssistantProvider
    sampled_ms: int
    voice_resolved: bool

    def __post_init__(self):
        if (type(self.application) is not AppFixtureReceipt
                or type(self.provider) is not AssistantProvider
                or type(self.voice_resolved) is not bool):
            raise ValueError("explicit assistant provider evidence required")
        bounded(self.sampled_ms,0,MAX_TIME)


@dataclass(frozen=True)
class AssistantVoiceSession:
    application: AppFixtureReceipt
    focus: FocusLease
    microphone: MicFixture
    issued_ms: int

    @property
    def actual_assistant_verified(self):
        return False

    @property
    def actual_capture_authorized(self):
        return False


@dataclass(frozen=True)
class VoiceCommandAdvice:
    app: App
    action: Action

    @property
    def dispatch_authorized(self):
        return False

    @property
    def actual_speech_verified(self):
        return False


COMMANDS={
    "open phone":App.PHONE,"افتح الهاتف":App.PHONE,
    "open whatsapp":App.WHATSAPP,"افتح واتساب":App.WHATSAPP,
    "open youtube":App.YOUTUBE,"افتح يوتيوب":App.YOUTUBE,
    "open maps":App.MAPS,"افتح الخرائط":App.MAPS,
    "open assistant":App.ASSISTANT,"افتح المساعد":App.ASSISTANT,
}


class AssistantIntegrationRoute(MapsIntegrationRoute):
    """Require current assistant LAUNCH, separate VOICE capability/consent,
    declared Google provider, exact current assistant focus and mic fixture.
    Generic VOICE remains blocked by the parent policy. No actual provider
    attestation, speech recognition, microphone capture or Android dispatch.
    One exact supplied transcript yields at most one LAUNCH suggestion;
    all subsequent app-specific gates remain mandatory.
    """
    def __init__(self,**limits):
        self._assistant_voice=None
        super().__init__(**limits)

    def stop_microphone(self):
        self._assistant_voice=None
        super().stop_microphone()

    def stop_apps(self):
        # Also retire a mic fixture prepared before assistant voice binding.
        self.stop_microphone()
        super().stop_apps()

    def _on_application_request(self,request):
        # Specialized requests also reach ApplicationManagementRoute's hook.
        self.stop_microphone()
        self._playback=None
        self._navigation_binding=self._navigation_sample=None
        super()._on_application_request(request)

    def _assistant_current(self,receipt,focus,mic,ticket,now_ms,provider,
                           launch_conditions,voice_conditions,mic_permission):
        if (type(provider) is not AssistantEvidence or provider.application is not receipt
                or provider.provider is not AssistantProvider.GOOGLE
                or provider.sampled_ms!=now_ms or not provider.voice_resolved
                or type(focus) is not FocusLease or focus.purpose is not AudioPurpose.ASSISTANT
                or type(mic) is not MicFixture):
            return False
        current=self.current_application(ticket,now_ms,launch_conditions)
        if (current is None or current is not receipt or receipt.request.app is not App.ASSISTANT
                or receipt.request.action is not Action.LAUNCH):
            return False
        flags=self._conditions(voice_conditions,now_ms,App.ASSISTANT,Action.VOICE)
        return (flags is not None and flags["consent"] is True
                and self.current_call(now_ms) is None
                and self.current_audio_focus(now_ms) is focus
                and self.current_microphone_fixture(now_ms,mic_permission) is mic)

    def begin_assistant_voice(self,receipt,focus,mic,ticket,now_ms,*,provider,
                              launch_conditions,voice_conditions,mic_permission):
        if self._assistant_voice is not None:
            return None
        if not self._assistant_current(receipt,focus,mic,ticket,now_ms,provider,
                launch_conditions,voice_conditions,mic_permission):
            self.stop_microphone()
            return None
        self._assistant_voice=AssistantVoiceSession(receipt,focus,mic,now_ms)
        return self._assistant_voice

    def current_assistant_voice(self,session,ticket,now_ms,*,provider,
                                launch_conditions,voice_conditions,mic_permission):
        if session is None or session is not self._assistant_voice:
            return None
        if (now_ms<session.issued_ms or not self._assistant_current(
                session.application,session.focus,session.microphone,ticket,now_ms,
                provider,launch_conditions,voice_conditions,mic_permission)):
            self.stop_microphone()
            return None
        return session

    def finish_voice_command(self,session,ticket,now_ms,transcript,*,provider,
                             launch_conditions,voice_conditions,mic_permission):
        if self.current_assistant_voice(session,ticket,now_ms,provider=provider,
                launch_conditions=launch_conditions,voice_conditions=voice_conditions,
                mic_permission=mic_permission) is None:
            return None
        # Always consume the voice session, including ambiguous or denied commands.
        self.stop_microphone()
        app=COMMANDS.get(normalize(transcript))
        if app is None or not self._apps.entry(app).eligible(Action.LAUNCH):
            return None
        # No suggestion for an interactive video app without parked evidence.
        if app is App.YOUTUBE and (voice_conditions.motion is not Motion.PARKED
                or not voice_conditions.parked_fresh):
            return None
        return VoiceCommandAdvice(app,Action.LAUNCH)
