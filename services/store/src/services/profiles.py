from ..errors import NotFound
from ..repositories.profiles import FIELDS


class ProfileService:
    def __init__(self, profiles):
        self.profiles = profiles

    def get(self, user_id: str) -> dict:
        return self.profiles.get(user_id)

    def save(self, user_id: str, data: dict) -> dict:
        """Version bumps only when something really changed. The version is part of
        every verdict cache key, so a real edit changes later recommendations (U1)."""
        try:
            current = self.profiles.get(user_id)
            changed = any(current[f] != data[f] for f in FIELDS)
        except NotFound:
            changed = False  # first save starts at version 1
        return self.profiles.upsert(user_id, data, bump=changed)
