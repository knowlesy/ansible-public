# Runbook — Developer & QA Self-Service Jobs

A step-by-step guide for Software Developers and QA to safely trigger their
permitted ad-hoc jobs from Rundeck. You can run **only** the jobs in the
`self-service` RBAC group; everything else is hidden by your role.

> **Golden rule:** these jobs are scoped to UAT/Shared environments and are
> designed to be safe to run yourself. If a job refuses with an `assert`
> failure, read the message — it is telling you a guard was not satisfied
> (wrong environment, missing option, or a required confirmation token).

## Before you start

1. Log in to Rundeck SSO (Entra ID). You'll land on the **AnsiblePlatform**
   project.
2. In the left nav choose **Jobs → self-service**. You should see exactly three
   jobs:
   - *Restart Nginx Upstream (zero-drop)*
   - *Seed MongoDB Test Data (UAT only)*
   - *Trigger ArgoCD Sync*
3. You never enter passwords or connection strings. The job fetches what it
   needs from Key Vault using the runner's identity.

---

## Job 1 — Restart Nginx Upstream (zero-drop)

Use when a UAT web node needs its Nginx restarted without dropping live test
traffic.

1. Click **Restart Nginx Upstream → Run**.
2. Fill the cascading options:
   - **target_tenant** → e.g. `abc`
   - **target_env** → e.g. `uat03`
   - **upstream_service** → leave as `nginx` unless told otherwise.
3. Click **Run Job Now**.
4. Watch the log: each node is drained → restarted → health-checked → returned
   to rotation **one at a time**. A green run means every node passed its
   `/healthz` check.
5. If a node fails its health check, the run stops and that node is left
   **drained** (out of rotation) on purpose — raise it with Platform/SRE.

---

## Job 2 — Seed MongoDB Test Data (UAT only)

Loads a sanitised dataset into an external MongoDB for testing.

1. Click **Seed MongoDB Test Data → Run**.
2. Options:
   - **target_env** → must be a UAT env (the job refuses anything else).
   - **dataset_name** → the published dataset key, e.g. `orders-sanitised-v3`.
   - **target_db** → destination database name.
   - **drop_existing** → `false` by default. Set `true` only if you want the
     collections recreated clean first.
3. Run. The job downloads the sanitised dataset, optionally drops collections,
   imports the documents, then deletes the local copy.
4. **Production is blocked by design** — if you somehow target a non-UAT env the
   job stops immediately with `Test-data seeding is permitted in UAT only`.

---

## Job 3 — Trigger ArgoCD Sync

Forces an immediate ArgoCD sync so you don't wait for the polling interval.

1. Click **Trigger ArgoCD Sync → Run**.
2. Options:
   - **target_env** → your environment, e.g. `uat03`.
   - **argocd_app** → the application name, e.g. `abc-uat-payments`.
   - **sync_prune** → `false` unless you intentionally want removed resources
     pruned.
3. Run. The job calls the ArgoCD API with a **project-scoped** token (you can
   only sync apps in your own tenant/env project) and then polls until the app
   reports **Synced + Healthy**.
4. The final log line shows the synced Git revision. If it never reaches
   Healthy within the timeout, the run fails — check the ArgoCD UI for the
   failing resource.

---

## Troubleshooting quick reference

| Symptom                                   | Meaning / action                                   |
|-------------------------------------------|----------------------------------------------------|
| `No nginx hosts resolved…`                | Wrong tenant/env combination — nothing matched.    |
| `…permitted in UAT environments only`     | You targeted a non-UAT env. Pick a UAT env.        |
| `Set X_confirm to '…'`                    | A destructive guard — type the exact token shown.  |
| ArgoCD sync never goes Healthy            | App-level failure; inspect the app in ArgoCD UI.   |
| Job not visible in your list              | It's outside your RBAC group — ask Platform/SRE.   |

> Need something not covered here (a prod change, a new dataset, a route
> change)? That's an SRE/Platform job — raise a request; do not attempt to
> escalate your own access.
