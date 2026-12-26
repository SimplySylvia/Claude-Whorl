### Added

- **Say how long each request and job may take, and the slow ones glow.** Under `[budgets]` in `.whorl/config.toml`, `requests = "1 s"` is for all of them and `"GET /api/orders" = "200 ms"` for one. The heat map and the Runtime view light up what takes longer, on every level: an app's box names the request in it that is furthest over. `whorl ingest` lists them too.
