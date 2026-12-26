def drops_one_and_stops(rows, name):
    for row in rows:
        if row.name == name:
            rows.remove(row)
            break


def drops_one_and_returns(rows, name):
    for row in rows:
        if row.name == name:
            return rows.remove(row)


def goes_over_a_copy(rows):
    for row in list(rows):
        if row.old:
            rows.remove(row)
    for row in rows[:]:
        rows.remove(row)


def goes_over_the_keys_as_they_were(seen):
    for key in list(seen):
        del seen[key]


def adds_work_as_it_goes(folders):
    for folder in folders:
        folders.append(folder.parent)


def changes_another(rows, others):
    for row in rows:
        others.remove(row)
        del row["old"]


def starts_over(rows):
    for row in rows:
        rows = [one for one in rows if one is not row]
        rows.pop()
