# Compliance Strategy — ISO 27001 Control 8.9 (Configuration Management)

This repository is the configuration-management control plane for the estate.
This document maps the repo's mechanisms to **ISO 27001:2022 Control 8.9
(Configuration Management)** and the adjacent controls it leans on, so an
auditor can trace each requirement to concrete, reviewable artifacts.

## What Control 8.9 requires

> *Configurations, including security configurations, of hardware, software,
> services and networks shall be established, documented, implemented, monitored
> and reviewed.*

Broken down, that means: **define** the desired state, **enforce** it
consistently, **detect** unauthorised change, and **review** every change with
an audit trail. This repo satisfies all four through three pillars.

---

## Pillar 1 — Establish & review: GitHub Actions peer review

The desired configuration is **declared as code** (playbooks, roles, inventory)
and is the single source of truth. No configuration reaches a host except
through `main`.

- **Documented & version-controlled:** every control lives in
  [`roles/`](../roles/) and [`playbooks/`](../playbooks/); history is the change
  log.
- **Peer review (segregation of duties):** branch protection requires a PR with
  at least one approving review before merge. The AI guardrails in
  [`.github/copilot-instructions.md`](../.github/copilot-instructions.md) keep
  generated changes within standard (FQCN, idempotency, no secrets).
- **Automated gates:** CI runs `ansible-lint` (production profile), `yamllint`,
  and `--syntax-check` so non-conforming configuration cannot merge.
- **Reviewed:** the PR record (author, reviewer, timestamp, diff) is the
  evidence that each configuration change was authorised and reviewed.

> Evidence for auditors: GitHub PR history + required-reviews branch-protection
> settings + CI run logs.

---

## Pillar 2 — Detect: Rundeck automated drift detection

Ansible is agentless, so there is no continuous daemon enforcing state between
runs. We close that gap with **scheduled check-mode drift detection**.

- [`playbooks/compliance/drift-detection.yml`](../playbooks/compliance/drift-detection.yml)
  re-probes the desired-state controls in `--check --diff` mode. Any `changed`
  result means the live host has drifted from the declared baseline.
- [`rundeck/iso27001-audit.yaml`](../rundeck/iso27001-audit.yaml) runs it **every
  4 hours**. On drift the job fails, emails SecOps, and POSTs a structured alert
  to the ELK `*-drift` index.
- CIS Level 1 posture is assessed continuously via
  [`cis-level1-audit.yml`](../playbooks/compliance/cis-level1-audit.yml), which
  defaults to **audit-only** (critical for the legacy Windows 2012 fleet) and
  only enforces when explicitly confirmed.

> Evidence for auditors: ELK `ansible-automation-drift` and
> `ansible-automation-cis` indices + Rundeck scheduled-execution history.

---

## Pillar 3 — Protect secrets: AKV dynamic runtime fetching

Configuration must not embed secrets. This repo **never stores secret material**
— not in git, not on target disks.

- Secrets (DB passwords, API tokens, TLS certs, connection strings) are fetched
  **at run time** from Azure Key Vault using
  `azure.azcollection.azure_keyvault_secret` (lookup) or
  `azure_rm_keyvaultsecret_info` (module), held in `no_log` facts, and scrubbed
  in `always` blocks.
- The [`nginx_ingress`](../roles/nginx_ingress/tasks/main.yml) role demonstrates
  the strongest form: the TLS cert/key are written only to an **in-memory ramfs
  mount** (never swappable to disk) and the Ansible facts are nulled immediately
  after nginx loads them.
- Authentication uses **Managed Identity** on Azure runners and **OIDC/Workload
  Identity** in GitHub Actions — no standing credentials. Legacy hosts that
  cannot use MSI receive secrets injected at runtime from Key Vault, still never
  committed.
- The ignore boundary ([`.copilotignore`](../.copilotignore)) blocks vault
  files, keys, certs and kubeconfigs from both source control and AI context.

> Evidence for auditors: Key Vault access policies/RBAC + access logs, runner
> Managed Identity assignment, and the absence of any secret in git history.

---

## Control coverage summary

| Requirement (8.9 + related)        | Mechanism                                   | Artifact |
|------------------------------------|---------------------------------------------|----------|
| Establish & document config        | Config-as-code in git                       | `roles/`, `playbooks/`, `inventory/` |
| Authorise & review changes         | PR peer review + branch protection          | GitHub PR history |
| Enforce consistently               | Idempotent FQCN roles via Rundeck           | `roles/`, `rundeck/jobs.yaml` |
| Monitor / detect drift (8.9)       | 4-hourly check-mode drift job               | `drift-detection.yml`, `iso27001-audit.yaml` |
| Security baseline (8.9)            | CIS L1 audit (audit-first)                  | `cis-level1-audit.yml` |
| Protect config secrets (8.24/8.12) | Runtime AKV fetch, in-memory only           | `nginx_ingress`, lookups |
| Logging & audit trail (8.15)       | Rundeck exec records → ELK                  | `iso27001-audit.yaml` |
| Access control (5.15/5.18)         | Rundeck RBAC personas + per-spoke Azure RBAC| `rundeck/jobs.yaml`, `docs/architecture.md` |
