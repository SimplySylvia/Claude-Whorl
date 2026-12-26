### Added

- **Whorl finds where work enters a Python app.** The routes of FastAPI, Flask and Django, the tasks of Celery and Dramatiq, and what runs at set times each start a flow on the map. A call such as `send_receipt.delay()` leads to its task.
