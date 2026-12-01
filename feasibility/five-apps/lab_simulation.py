"""Offline fixture only: no launch, transport, media or device adapter."""
from voice_confirmation import VoiceConfirmation
from policy import Motion

def simulate(transcript, simulated_motion):
    if not isinstance(simulated_motion, Motion):
        raise ValueError("invalid fixture")
    v=VoiceConfirmation()
    serial=v.begin(1,0)
    result=v.answer(1,serial,1,transcript,motion=Motion.PARKED,
        parked_fresh=True,installed=True,resolved=True,
        display_granted=True,capture_allowed=True)
    return {"fixture_motion":simulated_motion.name,
            "simulated_open":result=="eligible_for_attempt",
            "actual_launch":False}
