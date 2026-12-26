### Added

- **`engine/whorl platform` also reads Docker Compose, Kubernetes and Cloud Run files.** A service is joined to a database when its settings name it, as in `redis://cache:6379`. Common images such as `postgres`, `redis` and `nginx` are told by their name. Of a secret, Whorl keeps the name only.
