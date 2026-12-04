---
name: ci-cd
description: "CI/CD pipelines that build Docker images, push to AWS ECR and deploy to EC2 or ECS with smoke test and rollback, plus AWS CodePipeline/CodeBuild. Use when editing .github/workflows, bitbucket-pipelines.yml, buildspec.yml, or ECR/EC2/ECS deploy, CodePipeline, matrix builds, pipes, or rollback jobs."
---

# CI/CD (AWS ECR + EC2/ECS)

Build Docker images, push to AWS ECR, deploy to EC2 (SSH) or ECS (service update), with smoke test, multi-service ordering and automatic rollback. Same shape on GitHub Actions and Bitbucket Pipelines.

## 1. Detect the provider

| Found in repo | Read |
|---|---|
| `.github/workflows/` | GitHub files below |
| `bitbucket-pipelines.yml` | [references/bitbucket.md](references/bitbucket.md) |
| `buildspec.yml` / AWS CodePipeline | [references/codepipeline.md](references/codepipeline.md) - read when using AWS CodePipeline/CodeBuild |

GitHub references:
- [references/github-workflow-template.md](references/github-workflow-template.md) - the one full workflow YAML: build/push, smoke test, blue-green deploy, rollback, concurrency, tagging. Read when writing or editing it.
- [references/github-production-pipeline.md](references/github-production-pipeline.md) - read for selective builds (all-zero `before` SHA) or dependency-gated jobs where a skipped matrix job must count as success.

## 2. Secrets and credentials

- Secrets encrypted (GitHub Secrets; Bitbucket variables marked "Secured"); non-secret config as plain variables.
- Never write AWS credentials to a fixed host path (`~/.aws/credentials` persists between runs). Use a throwaway file and remove it on exit:

```bash
export AWS_SHARED_CREDENTIALS_FILE="$(mktemp)"
chmod 600 "${AWS_SHARED_CREDENTIALS_FILE}"
trap 'rm -f "${AWS_SHARED_CREDENTIALS_FILE}" "${ENV_FILE:-}"' EXIT
```

- App secrets go in a temp `--env-file` (also removed by the trap), never inline in `docker run`.

## 3. Multi-service ordering

Start in dependency order: broker/infrastructure, then consumers, then producers. A consumer must be up and subscribed before anything publishes, otherwise early messages are dropped or unprocessed. Roll back in the same spirit: keep the previous container (`<name>_previous`) until the new one passes its health check.

## 4. Checklist

```
□ trap cleanup credentials and env files
□ --restart always for pipeline `docker run` (compose uses `unless-stopped`)
□ docker image prune -f --filter 'until=24h' after deploy (keep recent images for manual rollback)
□ Rollback job/target exists; images tagged by commit SHA, not only :latest
□ Keep smoke-test/rollback logic in a host script; the pipeline just invokes it
□ App exposes /health (liveness) and /ready (readiness); smoke test hits /ready
```

## 5. Operations

- Ask-first answers: before asking the user a project-level question, read `.agents/memory/DECISIONS.md` (project-memory); use a recorded answer, else ask and record it.

Logs, alarms, error tracking, backups, migrations in the pipeline and environment promotion follow [operations.md](references/operations.md) (user rules).
