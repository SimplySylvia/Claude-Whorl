### Added

- **Three more rules check Python code.** WH003 finds a loop that removes from the list, set or dict it goes over, also with `del`. WH007 finds an `except` in a retry loop that keeps the failure to itself. WH015 finds one query or request for each item, with Django, SQLAlchemy, SQL drivers, `requests` and `httpx`.
