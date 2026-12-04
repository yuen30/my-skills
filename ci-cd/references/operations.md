Read when setting up logging, monitoring, alerts, backups or the database migration step of a deploy.

# Operations (user rules)

1. **Logs:** JSON lines with `request_id`, shipped to CloudWatch Logs with an explicit retention period (ask the user; e.g. 30 to 90 days).
2. **Alarms:** 5xx rate, p95 latency, queue depth/oldest message age, failed jobs, CPU/memory/disk, ECS task restarts or EC2 status checks. Each alarm notifies a named channel.
3. **Error tracking:** Sentry (or the project's tool) with `release` set to the commit SHA and PII scrubbing on.
4. **Backups:** RDS automated backups with point-in-time recovery; agree RPO/RTO with the user; rehearse a restore into staging at least quarterly and record the result.
5. **Migrations in the pipeline:** a separate step before the new app version starts. Migrations stay backward compatible (expand, deploy, then contract) so rollback works.
6. **Environments:** dev, staging and prod run the same image, promoted by commit SHA; only config differs.
