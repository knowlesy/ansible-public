# Ansible GitOps Platform — Proof of Concept

A **proof-of-concept** repository demonstrating a centralised, push-based Ansible
automation workflow for a multi-tenant Azure estate, orchestrated by **Rundeck**
and gated by **GitHub Actions** + **ArgoCD**.

> ⚠️ **This is a generic PoC.** All names — tenants (`AAA`, `ABC`, `DEF`, `GHI`),
> domains (`contoso`/`internal.contoso.net`), endpoints, subscriptions and
> resource IDs — are **placeholders**. There are no real organisations, secrets,
> or production references anywhere in this repo or its git history. Swap the
> placeholders for your own values to adapt it.

---

## What this demonstrates

A reference pattern for moving from a masterless/agent-based config model to a
**centralised GitOps workflow** where:

- **Ansible** is push-based and agentless — no daemon on targets.
- **Rundeck** is the scheduler, RBAC boundary, and audit layer.
- **GitHub Actions** gates what reaches `main` (peer review + lint).
- **ArgoCD** owns in-cluster (AKS) application state; Ansible bootstraps it.
- **Azure Key Vault** supplies all secrets at runtime — nothing sensitive lives
  in git or on target disks.

### Topology (generic)

- **Hub-and-Spoke** on Azure. One internal **Hub** tenant + several **Spoke**
  tenants, each in its own subscription.
- Mixed fleet: Windows Server (legacy + current), Ubuntu, CentOS/RHEL, Arch;
  plus Linux NVAs, Nginx, AKS, PostgreSQL, MongoDB, Service Bus, ELK/Kibana.
- Hosts are **never** hardcoded — they are discovered from **Azure Resource
  Manager** and grouped purely from a four-tag taxonomy:
  `Tenant`, `Environment`, `Role`, `OS`.

---

## Repository layout

```
ansible.cfg                     # speed (pipelining, fact cache) + JSON logging
.github/copilot-instructions.md # AI guardrails: FQCN, idempotency, tagging rules
collections/requirements.yml    # pinned Azure / k8s / Windows / DB / hardening deps

inventory/
  group_vars/all.yml            # global vars (DNS, NTP, ELK) — no secrets
  client_abc_spoke/
    azure_rm_abc.yml            # azure_rm dynamic inventory (tags -> groups)
    group_vars/uat.yml          # per-environment overrides

playbooks/                      # organised by Rundeck RBAC persona
  platform/                     #   onboarding, AKS node drain/reboot
  sre/                          #   NVA routes, Postgres maint, Service Bus DLQ
  self-service/                 #   nginx restart, Mongo test data, ArgoCD sync
  perf-test/                    #   DEBUG logging toggle (auto-revert)
  remediation/                  #   webhook-triggered disk reclamation
  compliance/                   #   drift detection + CIS L1 audit

roles/
  base_linux/                   # apt/dnf/pacman baseline via ansible_facts
  base_windows/                 # legacy TLS registry vs native OpenSSH
  azure_nva/                    # IP forwarding + atomic iptables ruleset
  nginx_ingress/                # TLS cert fetched from Key Vault into RAM only

rundeck/
  jobs.yaml                     # all jobs: RBAC groups, options, node filters
  iso27001-audit.yaml           # 4-hourly drift job + exec-audit forwarding

docs/
  architecture.md               # how Rundeck -> Ansible -> dynamic inventory works
  runbooks/developer-self-service.md
  compliance-strategy.md        # mapping to ISO 27001 Control 8.9
```

---

## How targeting works

Rundeck exposes cascading options (Tenant → Environment → Role) and composes them
into an Ansible set-intersection filter against the dynamically-built groups:

```bash
ansible-playbook playbooks/self-service/restart-nginx-upstream.yml \
  --limit "role_nginx:&tenant_abc:&env_uat03"
```

Because groups come from live Azure tags, playbooks always act on the current
fleet with zero inventory edits. Full detail in
[docs/architecture.md](docs/architecture.md).

---

## Conventions enforced across the repo

- **FQCN everywhere** (`ansible.builtin.copy`, `azure.azcollection.azure_rm_aks`).
- **Idempotent** — `command`/`shell` always guarded with `changed_when`/`creates`.
- **Safe by default** — destructive jobs require a typed confirmation token,
  support `--check`, and roll node-by-node (`serial` / `max_fail_percentage`).
- **Secrets at runtime only** — fetched from Key Vault into `no_log` facts,
  scrubbed in `always` blocks; the [nginx_ingress](roles/nginx_ingress/) role
  keeps TLS material on an in-memory ramfs mount, never on disk.
- **Multi-tenant isolation** — per-spoke subscriptions + Azure RBAC, reinforced
  by inventory scoping and in-play asserts.

---

## Getting started

```bash
# 1. Install pinned collection + role dependencies
ansible-galaxy collection install -r collections/requirements.yml -p ./collections
ansible-galaxy role install -r collections/requirements.yml

# 2. Authenticate to Azure (Managed Identity on runners; az login locally)
az login

# 3. Validate before running anything
ansible-playbook --syntax-check playbooks/<persona>/<playbook>.yml

# 4. Dry-run the drift detector against a scope
ansible-playbook playbooks/compliance/drift-detection.yml \
  --check --diff --limit tenant_abc -e drift_scope=tenant_abc

# 5. Import the Rundeck job catalogue
rd jobs load -f rundeck/jobs.yaml           -F yaml --project AnsiblePlatform
rd jobs load -f rundeck/iso27001-audit.yaml -F yaml --project AnsiblePlatform
```

Secrets are never supplied on the command line — the Vault password comes from
`ANSIBLE_VAULT_PASSWORD_FILE` (or Rundeck Key Storage via `--vault-password-file`),
and all other secrets are read from Azure Key Vault at runtime.

---

## Status

Proof of concept. Playbooks pass `ansible-playbook --syntax-check` and all YAML
parses. Adapt the placeholder tenants, domains, vault URLs and subscription
references to your environment before any real use.
