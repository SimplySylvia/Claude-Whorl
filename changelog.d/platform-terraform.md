### Added

- **`engine/whorl platform` lists what your app is deployed on,** from the Terraform or OpenTofu files in your repo, on AWS and Google Cloud: each service, function, database, cache, queue and bucket, the image it runs, and who uses whom. Files are only read. Terraform's state, `.tfvars` and `.env` files are never opened, and Whorl never signs in to a cloud. The map gets a layer for this next.
