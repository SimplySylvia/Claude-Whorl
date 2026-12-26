import time


def saves(row):
    for attempt in range(3):
        try:
            store.save(row)
            return
        except Exception:  # WH007
            pass


def connects():
    while True:
        try:
            client.connect()
            break
        except ConnectionError:  # WH007
            time.sleep(1)


async def counts_down(row):
    tries = 5
    while tries > 0:
        try:
            await store.save(row)
            break
        except OSError:  # WH007
            tries -= 1
            await asyncio.sleep(1)
