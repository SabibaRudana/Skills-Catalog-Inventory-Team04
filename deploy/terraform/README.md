# Terraform / Infrastructure Manager

Infrastructure as code for the same GCP setup that `deploy/provision.sh` and `deploy/deploy.sh` build.
[Infrastructure Manager](https://cloud.google.com/infrastructure-manager/docs) runs these ordinary
Terraform files inside your project and keeps the state there. You do not need Terraform installed.

**Use this or the shell scripts, not both**, on the same project. The two would try to create the
same resources.

```bash
INVOKERS="user:you@gmail.com user:teammate@gmail.com" ./deploy/infra-manager.sh up   # create, or update for a release
./deploy/infra-manager.sh down                                                       # destroy everything it created
```

`up` is safe to run again. Run it for every release: it rebuilds the image, re-applies Terraform and
runs the schema and seed job. Project, region and names come from `deploy/config.sh`. Set
`DEPLOYMENT` to change the Infrastructure Manager deployment name (default `skills-catalog`).

## What is in Terraform

APIs, Artifact Registry, the `skills-run` service account and its IAM, the data bucket, Cloud SQL,
the database user with a generated password, the `DATABASE_URL` secret, the private Cloud Run service,
the invoker list and the `skills-db-init` job.

What is not:
- **Building the image and uploading the seed spreadsheet.** `infra-manager.sh` does both.
- **The billing budget.** Create one in Console > Billing > Budgets.
- **The `infra-manager` service account that runs Terraform.** `infra-manager.sh` creates it and gives
  it project roles. `down` leaves it in place. Delete it by hand if you are done with the project.

## Why the first run applies twice

Cloud Run needs an image that exists, but the Artifact Registry repository for our image is created by
this same Terraform. So the first apply uses Google's public `hello` image. Then the script builds and
pushes the real image and applies again with it.

## Things to know

- **Changing `INVOKERS`** updates the access list on the next `up`. Anyone you remove loses access.
- **Outputs** (service URL, image repository, bucket, SQL connection name) are printed at the end of
  `up`. To see them again, run
  `gcloud infra-manager deployments describe skills-catalog --location us-central1`.
- **`pause.sh` / `resume.sh`** work here too. The next `up` restarts a paused database, because
  Terraform resets it to always on.
- **State holds the generated database password.** Infrastructure Manager keeps the state in a bucket
  in your project. Never make that bucket public.
- **Check the files without GCP:** `terraform init -backend=false && terraform validate`.
