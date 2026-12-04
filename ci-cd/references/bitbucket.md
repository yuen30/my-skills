Read when writing or editing bitbucket-pipelines.yml or Bitbucket Deployments/approvals.

# Bitbucket Pipelines (AWS ECR + EC2/ECS)

Same validate, build, deploy, rollback shape as GitHub Actions. Keep smoke-test and blue-green rollback in a host script (`/opt/deploy/deploy.sh`); `atlassian/ssh-run` only invokes it. Expose rollback as a `pipelines.custom` manual pipeline. Pipes used: `atlassian/aws-ecr-push-image`, `atlassian/ssh-run`, `atlassian/aws-ecs-deploy` (pin versions).

## Deployments approvals

`deployment: staging` / `production` ties a step to a Deployment environment with environment-scoped variables (separate `AWS_ACCESS_KEY_ID` per environment) and optional required reviewers (`Repository settings > Deployments > production > Enable deployment permissions`).

```yaml
- step:
    name: Deploy to Production
    deployment: production
    trigger: manual
```

`trigger: manual` and environment approval are two independent gates. `trigger: manual` means someone must click Run. Environment approval means a specific approver signs off. Use both for production.

## Bitbucket pitfalls

| Pitfall | Fix |
|---|---|
| Docker build fails with no daemon | Missing `services: [docker]` on the step |
| Deploy step runs without approval | "Deployment permissions" not enabled on the environment in repo settings |
| Stale image cached across builds | `definitions.caches.docker-layer` persists `/var/lib/docker`; change the cache key (or clear it in the UI) if a base image update is not picked up |
| Docker step out of memory | Raise `definitions.services.docker.memory` (default 1024 MB) |
| Secrets visible in logs | Mark variables "Secured"; never `echo` them |
| Pipeline never deploys `main` | `pipelines.branches` key must match the branch name exactly |
