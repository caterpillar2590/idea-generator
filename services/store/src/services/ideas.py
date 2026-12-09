from ..errors import Invalid, NotFound


class IdeaService:
    def __init__(self, ideas, profiles, cache):
        self.ideas, self.profiles, self.cache = ideas, profiles, cache

    def create(self, user_id, title, text, source):
        return self.ideas.create(user_id, title.strip(), source, text)

    def add_version(self, idea_id, text):
        v = self.ideas.add_version(idea_id, text)
        self.cache.invalidate_idea(idea_id)   # old verdicts are for old text
        return v

    def record_verdict(self, idea_id, version, payload, run_id, profile_version, rubric_version):
        if profile_version is None:
            idea = self.ideas.get(idea_id)
            try:
                profile_version = self.profiles.get(idea["user_id"])["version"]
            except NotFound:
                profile_version = None
        rubric_version = rubric_version or (payload.get("versions") or {}).get("rubrics")
        v = self.ideas.save_verdict(idea_id, version, run_id, payload, profile_version, rubric_version)
        return {**v, "dimension_scores": self.ideas.dimension_scores(v["id"])}

    def get_verdict(self, idea_id, version=None):
        v = self.ideas.latest_verdict(idea_id, version)
        return {**v, "dimension_scores": self.ideas.dimension_scores(v["id"])}

    def compare(self, a: str, b: str):
        """Two ideas side by side on all six dimensions (U9)."""
        if a == b:
            raise Invalid("choose two different ideas")
        sides = {}
        for key, iid in (("a", a), ("b", b)):
            idea = self.ideas.get(iid)
            v = self.get_verdict(iid)
            sides[key] = {"idea_id": iid, "title": idea["title"], "version": v["version"], "verdict": v["verdict"],
                          "score": v["score"], "confidence": v["confidence"],
                          "dims": {d["dimension"]: d["score"] for d in v["dimension_scores"]}}
        dims = sorted(set(sides["a"]["dims"]) | set(sides["b"]["dims"]))
        rows = []
        for d in dims:
            sa, sb = sides["a"]["dims"].get(d), sides["b"]["dims"].get(d)
            rows.append({"dimension": d, "a": sa, "b": sb, "diff": None if sa is None or sb is None else round(sa - sb, 2)})
        for s in sides.values():
            s.pop("dims")
        return {"a": sides["a"], "b": sides["b"], "dimensions": rows}
