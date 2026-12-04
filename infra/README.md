# Deploying AgentCost on AWS with Terraform

This module runs the container on **ECS Fargate** behind an **Application Load Balancer**,
with the image stored in **ECR** and logs in **CloudWatch**.

> ✅ **Validated.** `terraform init` and `terraform validate` both pass on **Terraform v1.17.2**
> with **AWS provider v5.100.0**; the generated `.terraform.lock.hcl` is committed, so the provider
> version is pinned.
>
> ⚠️ **Not applied.** Validated is not deployed — the configuration is correct, but no AWS account
> exists yet, so nothing has been created and `terraform plan` has not been run. Read the cost
> warning below before applying.

---

## What gets created

| Resource | Purpose |
|---|---|
| `aws_ecr_repository` | stores the Docker image (`agentcost-app`) |
| `aws_ecs_cluster` + `aws_ecs_task_definition` + `aws_ecs_service` | runs the container (0.25 vCPU, 512 MB) |
| `aws_lb` + `aws_lb_target_group` + `aws_lb_listener` | public HTTP endpoint on port 80 |
| `aws_security_group` × 2 | ALB open on 80, container reachable only from the ALB |
| `aws_iam_role` × 2 | task execution role (ECR pull + logs) and task role |
| `aws_cloudwatch_log_group` | container logs, 14-day retention |

The module uses the account's **default VPC** to stay small and readable. A production setup
would create its own VPC with private subnets and a NAT gateway.

---

## 💸 Cost warning — read this first

| Resource | Approx. cost |
|---|---|
| Application Load Balancer | **~$16–18 / month** (this is *not* free tier) |
| Fargate 0.25 vCPU / 0.5 GB | ~$9 / month if always on |
| ECR storage | a few cents |
| CloudWatch logs | a few cents |

**Roughly $20–25/month if you leave it running.** Free tier does not cover the ALB.
For a portfolio demo, apply it, take the screenshot, then:

```bash
terraform destroy
```

If you want zero cost, the Render deployment in the main README is the free option —
this module exists to show real infrastructure-as-code.

---

## Steps

### 1. Install and configure

```bash
# install terraform (Windows: winget install Hashicorp.Terraform)
terraform -version

# AWS credentials — needs an account with an access key
aws configure
#   AWS Access Key ID, Secret, region ap-south-1, output json
```

### 2. Check the code before spending anything

```bash
cd infra
terraform init
terraform validate
terraform plan
```

`plan` shows every resource it *would* create. Nothing is charged yet.

### 3. Create the infrastructure

```bash
terraform apply          # type "yes"
```

Terraform prints `url` and `ecr_repository_url` when it finishes.

### 4. Build and push the image

```bash
# from the repository root
ECR=$(terraform -chdir=infra output -raw ecr_repository_url)

aws ecr get-login-password --region ap-south-1 \
  | docker login --username AWS --password-stdin "${ECR%%/*}"

docker build -t "$ECR:latest" .
docker push "$ECR:latest"
```

### 5. Roll the service onto the new image

```bash
aws ecs update-service \
  --cluster "$(terraform -chdir=infra output -raw cluster_name)" \
  --service "$(terraform -chdir=infra output -raw service_name)" \
  --force-new-deployment
```

Wait ~2 minutes, then open the `url` output → `/dashboard`.

### 6. Tear it down

```bash
terraform destroy        # type "yes"
```

---

## Files

| File | Contents |
|---|---|
| `versions.tf` | Terraform + AWS provider versions, provider block, default tags |
| `main.tf` | tags, caller identity, default VPC and subnets |
| `variables.tf` | region, project name, image tag, CPU/memory, budget |
| `ecr.tf` | image repository + lifecycle rule (keeps 10 images) |
| `iam.tf` | execution role and task role |
| `logs.tf` | CloudWatch log group |
| `alb.tf` | security groups, load balancer, target group (`/healthz`), listener |
| `ecs.tf` | cluster, task definition, service |
| `outputs.tf` | URL, ECR URL, cluster/service names, log group |

---

## Known gaps (honest list)

- **SQLite inside the container** — data resets whenever a task is replaced. Phase 7: RDS Postgres.
- **No HTTPS** — the listener is HTTP only; a real deployment needs ACM + a 443 listener.
- **Single task** — `desired_count = 1`, no autoscaling policy yet.
- **Default VPC** — fine for a demo, not for production.
- **Secrets** — no API keys are passed here; they belong in SSM Parameter Store or Secrets Manager.
