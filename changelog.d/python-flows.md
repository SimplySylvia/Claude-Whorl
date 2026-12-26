### Added

- **A flow of a Python app shows its database steps and its replies.** `raise HTTPException(404)`, `abort(404)`, `jsonify(…), 422` and Django's answers are the ends of the flow, each with its condition. A call to SQLAlchemy, Django's models, `requests` or `stripe` is a step, also when nothing says `await`.
