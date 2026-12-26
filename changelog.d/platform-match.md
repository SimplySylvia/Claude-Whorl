### Added

- **An app's box on the first picture says where it runs,** when the repo's Terraform, Kubernetes, Cloud Run or Docker Compose files tell. `engine/whorl platform` says why each match was made, and which apps have none. `engine/whorl platform --runs <part> <app's folder>` fills in a missing one, for the whole team, in `.whorl/overrides.json`.
