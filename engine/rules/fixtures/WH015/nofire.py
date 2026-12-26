def asks_for_all_at_once(users):
    teams = Team.objects.filter(id__in=[user.team_id for user in users])
    for user in users:
        user.team = next(team for team in teams if team.id == user.team_id)


def asks_for_each_group(session, ids):
    for start in range(0, len(ids), 100):
        keep(session.scalars(select(User).where(User.id.in_(ids[start : start + 100]))))


def asks_for_each_chunk(session, ids):
    for chunk in chunked(ids, 100):
        keep(session.execute(select(User).where(User.team == chunk.team)))


def finds_the_first(names):
    for name in names:
        user = User.objects.filter(name=name).first()
        if user:
            return user


def walks_down(names):
    parent = None
    for name in names:
        folder = Folder.objects.get(name=name, parent=parent)
        parent = folder.id
    return parent


def asks_a_few_things():
    for kind in ("open", "closed"):
        keep(Order.objects.filter(kind=kind).count())
    for number in range(3):
        keep(Order.objects.filter(level=number).count())
    for kind in Order.KINDS:
        keep(Order.objects.filter(kind=kind).count())


def saves_each(session, rows):
    for row in rows:
        Row.objects.create(name=row.name)
        session.execute(update(Row).where(Row.id == row.id).values(seen=True))
        cursor.execute("INSERT INTO visits (id) VALUES (%s)", [row.id])


def asks_the_same(rows, number):
    for row in rows:
        row.team = Team.objects.get(id=number)


def puts_a_query_together(names):
    found = Order.objects.none()
    for name in names:
        found |= Order.objects.filter(name=name)
    return found


def asks_another_table_each_time(models):
    for model in models:
        keep(model.objects.filter(old=True).count())


def holds_each_row(rows):
    for row in rows:
        with transaction.atomic():
            keep(Row.objects.filter(id=row.id).select_for_update().get())
