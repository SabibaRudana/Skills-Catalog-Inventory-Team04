# Terraform / Infrastructure Manager

Infrastructure as code for the same GCP setup that `deploy/provision.sh` and `deploy/deploy.sh` build.
Infrastructure Manager runs these ordinary Terraform files for you; you can also run them with the
Terraform or OpenTofu CLI.

**Use this or the shell scripts, not both**, on the same project.

```bash
INVOKERS="user:you@gmail.com" ./deploy/infra-manager.sh up   # create/update
./deploy/infra-manager.sh down                               # destroy
```

What is in Terraform: APIs, Artifact Registry, service account and IAM, bucket, Cloud SQL, database
user with a generated password, the `DATABASE_URL` secret, the private Cloud Run service and the
`skills-db-init` job.

What is not: building the image, uploading the seed spreadsheet (the script does both), and the
billing budget (create it in the console or with `provision.sh`).

The generated database password lives in Terraform state (kept by Infrastructure Manager in your
project), so never make that state bucket public.

Check the files without GCP: `terraform init -backend=false && terraform validate`.
