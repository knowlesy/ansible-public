# Architecture — Rundeck → Ansible → Azure Dynamic Inventory

This document explains how a target selection in Rundeck becomes a precise set of
Azure VMs that Ansible acts on, using the Hub/Spoke tag taxonomy. It is the
reference for how the moving parts in this repo connect.

## 1. The control plane at a glance

```
   Operator / Webhook
          │  (picks Tenant → Env → Role, or posts an alert)
          ▼
   ┌──────────────┐    job def: rundeck/jobs.yaml
   │   Rundeck    │    RBAC group = persona (platform/sre/self-service/…)
   └──────┬───────┘
          │  builds an Ansible --limit / node filter from cascading options
          ▼
   ┌──────────────┐    ansible.cfg → inventory plugin enabled
   │ ansible-     │    reads azure_rm_*.yml  ──►  Azure Resource Manager API
   │ playbook     │                              (Managed Identity, Reader)
   └──────┬───────┘    ARM returns VMs + tags  ◄──┘
          │  groups built from tags: tenant_*, env_*, role_*, os_*
          ▼
   ┌──────────────┐
   │ Target VMs   │   SSH (Linux)  /  WinRM (Windows)
   └──────────────┘   secrets fetched in-memory from Azure Key Vault
```

There is **no Ansible agent** on targets and no static host list. Rundeck is the
scheduler/RBAC/audit layer; ArgoCD owns in-cluster (AKS) application state;
GitHub Actions gates what reaches `main`.

## 2. The tag taxonomy is the contract

Every managed Azure VM carries four tags. They are the *only* basis for grouping:

| Tag           | Example values                                  | Becomes group     |
|---------------|-------------------------------------------------|-------------------|
| `Tenant`      | `aaa`, `abc`, `def`, `ghi`                      | `tenant_<value>`  |
| `Environment` | `uat01`–`uat05`, `shared01`, `info01`, `hub01`  | `env_<value>`     |
| `Role`        | `nva`, `nginx`, `aks`, `db`                     | `role_<value>`    |
| `OS`          | `windows-2012`, `windows-2025`, `ubuntu`, …     | `os_<value>`      |

The `azure.azcollection.azure_rm` plugin
([`inventory/client_abc_spoke/azure_rm_abc.yml`](../inventory/client_abc_spoke/azure_rm_abc.yml))
turns those tags into groups via `keyed_groups`, and derives OS-family /
power-state groups via `conditional_groups`. Hosts missing a tag fall into
`*_untagged` groups and fleet playbooks `assert` against that to fail fast.

**Hub vs Spoke** falls straight out of the same tags:

- **Hub (`AAA`)** → `tenant_aaa` with `env_hub01` / `env_hub02`. Holds shared
  services: ELK/Kibana (in AKS), the central Key Vault, the NVAs that route
  between spokes.
- **Spokes (`ABC`, `DEF`, `GHI`)** → `tenant_abc` etc., each with its own
  subscription, its own `azure_rm_*.yml`, and its own per-tenant Key Vault.
  The Rundeck runner's Managed Identity is granted Reader on **one spoke
  subscription**, so the tenant boundary is enforced at Azure RBAC — a job for
  ABC physically cannot enumerate DEF's hosts.

## 3. How Rundeck passes the target to Ansible

A Rundeck job exposes **cascading options** — the operator picks `tenant`, then
`environment`, then (optionally) `role`. Rundeck composes those into an Ansible
`--limit` intersection expression:

```bash
ansible-playbook playbooks/self-service/restart-nginx-upstream.yml \
  --limit "role_nginx:&tenant_abc:&env_uat03"
```

`:&` is Ansible's set-intersection: "hosts that are nginx **and** belong to ABC
**and** are in UAT03". Because the groups are generated from Azure tags at run
time, the playbook always acts on the *current* fleet — VMs scaled in/out by
Azure appear/disappear automatically with no inventory edits.

For webhook-driven remediation, the ELK alert payload carries the offending
hostname, which Rundeck maps to `--limit "<alert_host>"` so the playbook scopes
to exactly that VM (see
[`clear-nva-disk.yml`](../playbooks/remediation/clear-nva-disk.yml)).

## 4. Multi-tenant safety rails

1. **Azure RBAC** — runner identity scoped per spoke subscription (hard boundary).
2. **Inventory scope** — each spoke has its own `azure_rm_*.yml`; jobs select it.
3. **`--limit` intersection** — narrows to tenant ∩ env ∩ role.
4. **In-playbook `assert`** — resolved host count must be > 0 and within bounds
   before any mutation; destructive jobs additionally require a typed
   confirmation `extra_var` (e.g. `PURGE <ns>/<entity>`).
5. **`serial:` / `max_fail_percentage:`** — fleet changes roll node-by-node so a
   bad change is caught on host #1, not all of them.

## 5. Secrets flow (never on disk, never in git)

Connection strings, DB passwords, API tokens and TLS certs are pulled at run
time from Azure Key Vault using `azure.azcollection.azure_keyvault_secret`
(lookup) or `azure_rm_keyvaultsecret_info` (module), held in a `no_log` fact,
used, then scrubbed in an `always` block. The Rundeck runner authenticates to
Key Vault with its Managed Identity (`auth_source: msi`); GitHub Actions uses
OIDC/Workload Identity. See [`compliance-strategy.md`](compliance-strategy.md).

## 6. Where each concern lives

| Concern                        | Location                                            |
|--------------------------------|-----------------------------------------------------|
| Connection/perf tuning         | [`ansible.cfg`](../ansible.cfg)                     |
| Global vars (DNS/NTP/ELK)      | [`inventory/group_vars/all.yml`](../inventory/group_vars/all.yml) |
| Dynamic inventory (per spoke)  | `inventory/<spoke>/azure_rm_*.yml`                  |
| Job catalogue + RBAC + options | [`rundeck/jobs.yaml`](../rundeck/jobs.yaml)         |
| Reusable config                | [`roles/`](../roles/)                               |
| Drift / audit                  | [`playbooks/compliance/`](../playbooks/compliance/) |
