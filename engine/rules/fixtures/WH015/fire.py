import requests


def asks_for_each_team(users):
    for user in users:
        user.team = Team.objects.filter(id=user.team_id).first()  # WH015


async def asks_for_each_row(session, rows):
    for row in rows:
        statement = select(User).where(User.id == row.owner_id)
        found = await session.execute(statement)  # WH015
        row.owner = found.scalar_one()


def asks_with_sql(cursor, rows):
    for row in rows:
        cursor.execute("SELECT name FROM users WHERE id = %s", [row.owner_id])  # WH015
        row.owner = cursor.fetchone()


def requests_each(repos):
    stars = {}
    for repo in repos:
        stars[repo] = requests.get(f"https://api.example.com/repos/{repo}", timeout=5).json()  # WH015
    return stars


def gets_by_id(session, ids):
    return_value = []
    for number in ids:
        return_value.append(session.get(User, number))  # WH015
    return return_value


class Orders:
    def get_owner(self, number):
        return self.user_repository.find_one(number)

    def add_owners(self, orders):
        for order in orders:
            order.owner = self.get_owner(order.user_id)  # WH015
