def drops_old(rows):
    for row in rows:
        if row.old:
            rows.remove(row)  # WH003


def drops_by_number(rows):
    for number, row in enumerate(rows):
        if row.old:
            del rows[number]  # WH003


def forgets(self, now):
    for key in self.seen.keys():
        if self.seen[key] < now:
            self.seen.pop(key)  # WH003
