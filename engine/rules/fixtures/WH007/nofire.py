import time


def says_so_after(row):
    for attempt in range(3):
        try:
            return store.save(row)
        except OSError:
            time.sleep(1)
    raise RuntimeError("not saved")


def says_so_in_the_else(row):
    for attempt in range(3):
        try:
            store.save(row)
            break
        except OSError:
            pass
    else:
        raise RuntimeError("not saved")


def logs(row):
    for attempt in range(3):
        try:
            store.save(row)
            return
        except OSError as error:
            logger.warning("save failed: %s", error)


def tries_another(names):
    for name in names:
        try:
            use(name)
            return
        except ImportError:
            pass


def waits_for_work(work):
    while True:
        try:
            handle(work.get(timeout=1))
            return
        except queue.Empty:
            continue


def skips_bad_rows(rows):
    for number in range(len(rows)):
        try:
            rows[number] = int(rows[number])
        except ValueError:
            pass


def does_without(row):
    for attempt in range(3):
        try:
            row.picture = load(row)
        except OSError:
            pass
        try:
            store.save(row)
            return
        except OSError as error:
            logger.warning("save failed: %s", error)
