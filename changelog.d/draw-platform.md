### Added

- **`whorl draw platform --compare main` draws what a change does to what runs where,** from the Terraform, Kubernetes, Cloud Run or Docker
  Compose files. A part that changes says which of its settings differ.
- **Every `whorl draw` first says which databases, buckets, queues and topics the change would delete or replace,** and why: "This change
  would replace the bucket “shop-files” (S3) with an empty one: `bucket` changes from “shop-files” to “shop-uploads”". It knows the
  settings that AWS and Google Cloud can't change in place, and `moved` and `removed` blocks. It never runs Terraform.
