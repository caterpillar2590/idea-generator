from ..errors import Conflict


class RunService:
    def __init__(self, runs):
        self.runs = runs

    def decide(self, approval_id, decision):
        try:
            return self.runs.decide_approval(approval_id, decision)
        except ValueError as e:
            raise Conflict(str(e))
