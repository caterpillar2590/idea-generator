class UserService:
    def __init__(self, users):
        self.users = users

    def register(self, email: str, password_hash: str) -> dict:
        return self.users.create(email.strip().lower(), password_hash)

    def get(self, user_id: str) -> dict:
        return self.users.get(user_id)

    def by_email(self, email: str) -> dict:
        return self.users.get_by_email(email.strip().lower())
