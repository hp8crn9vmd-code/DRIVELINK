"""Synthetic voice confirmation; never authorizes moving/unknown video."""
from policy import App, Action, Motion, evaluate
import unicodedata

YES={"اوافق","أوافق","موافق","نعم","اوكي","أوكي","اوك","أوك","تمام","تجاوز","yes","ok","okay","agree","continue"}
NO={"لا","رفض","الغاء","إلغاء","no","cancel","stop"}

def normalize(value):
    if not isinstance(value,str) or len(value)>128:
        return ""
    return " ".join(unicodedata.normalize("NFKC",value).casefold().strip(" .!؟?،").split())

class VoiceConfirmation:
    def __init__(self):
        self.pending=None
        self.serial=0
    def begin(self,generation,now):
        if type(generation) is not int or not 0<generation<=2**63-1 or type(now) is not int or not 0<=now<=2**63-1-15000:
            raise ValueError('invalid confirmation identity or clock')
        if self.serial>=2**63-1:
            raise ValueError('confirmation serial exhausted')
        self.serial+=1
        self.pending=(generation,self.serial,now+15000)
        return self.serial
    def cancel(self):
        self.pending=None
    def answer(self,generation,serial,now,transcript,*,motion,parked_fresh,installed,resolved,display_granted,capture_allowed):
        if type(generation) is not int or type(serial) is not int or self.pending is None or self.pending[:2]!=(generation,serial):
            return "stale"
        if type(now) is not int or not 0<=now<=2**63-1:
            return 'invalid_clock'
        expiry=self.pending[2]
        self.cancel()
        if now>=expiry or now<expiry-15000:
            return "expired"
        word=normalize(transcript)
        if word in NO:
            return "cancelled"
        if word not in YES:
            return "unclear"
        return evaluate(App.YOUTUBE,Action.VIDEO,installed=installed,resolved=resolved,
                        consent=True,motion=motion,parked_fresh=parked_fresh,
                        display_granted=display_granted,capture_allowed=capture_allowed)
