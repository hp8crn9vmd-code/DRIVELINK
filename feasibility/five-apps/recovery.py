"""Host-only bridge; caller serializes all OEM and app events."""
from policy import App, Action, AppLifecycle, DiscoveryReport, LifecycleState

class RecoveryBridge:
    def __init__(self, coordinator):
        self.oem=coordinator
        self.life=AppLifecycle()
        self.media=None
        self.pending=None

    def attach(self,report):
        if type(report) is not DiscoveryReport or not self.oem._current(report.generation) or not self.life.attach(report):
            return False
        self.media=None
        self.pending=None
        return True

    def synchronize(self):
        if self.life.engine.report is None:
            return False
        generation=self.life.engine.generation
        if not self.oem._current(generation):
            self.life.detach(generation)
            self.media=None
            self.pending=None
            return False
        current=self.oem.media
        if not self.oem.allowed(current):
            self.life.suspend(generation)
            self.media=None
            self.pending=None
            return False
        if current is not self.media:
            self.life.suspend(generation)
            self.life.release(generation)
            self.media=current
            self.pending=None
        return True

    def request(self,app,action,**conditions):
        if not self.synchronize():
            return "blocked_display",None
        if "display_granted" in conditions:
            raise ValueError("display grant is owned by OEM coordinator")
        result,ticket=self.life.request(self.life.engine.generation,app,action,display_granted=True,**conditions)
        if ticket is not None:
            self.pending=ticket
        return result,ticket

    def resume(self,**conditions):
        if not self.synchronize():
            return "blocked_display",None
        snapshot=self.oem.resume_snapshot(self.media)
        if snapshot is None:
            return "no_checkpoint",None
        return self.request(App[snapshot.screen.upper()],Action.LAUNCH,**conditions)

    def complete(self,ticket,*,launched,**conditions):
        if not self.synchronize() or ticket is None or ticket is not self.pending:
            return "stale"
        if type(launched) is not bool:
            return "stale"
        if launched:
            if "display_granted" in conditions:
                raise ValueError("display grant is owned by OEM coordinator")
            decision=self.life.engine.report.evaluate(ticket.generation,ticket.app,ticket.action,display_granted=True,**conditions)
            if decision!="eligible_for_attempt":
                self.life.engine.cancel(ticket)
                self.life.active=None
                self.life.state=LifecycleState.FAILED
                self.pending=None
                return decision
        result=self.life.complete(ticket,launched=launched)
        if result=="reported_launched":
            self.oem.save(self.media,ticket.app.name.lower())
        if result!="stale":
            self.pending=None
        return result
