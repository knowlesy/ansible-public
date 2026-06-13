# Copilot / AI Agent Instructions — Ansible GitOps Platform

These instructions govern **all** AI-generated content (GitHub Copilot, Cursor, Claude,
Gemini) in this repository. They are normative. If a suggestion conflicts with a rule
below, the rule wins.

## 1. Repository purpose

This repo is the single source of truth for an **Ansible GitOps workflow orchestrated by
Rundeck** across a 100% Azure Hub-and-Spoke estate. Ansible is **push-based and agentless**:
there is no continuous daemon. Rundeck schedules runs; GitHub Actions gates merges; ArgoCD
owns in-cluster (AKS) state. Generated code must respect those boundaries — do not invent an
Ansible "controller" or pull-mode agent.

## 2. Non-negotiable Ansible standards

### 2.1 Fully Qualified Collection Names (FQCN)
Always use FQCNs for every module, plugin, and role action. Never use short names.

- ✅ `ansible.builtin.copy`, `azure.azcollection.azure_rm_aks`, `kubernetes.core.k8s`
- ❌ `copy`, `azure_rm_aks`, `k8s`

### 2.2 Idempotency
Every task must converge — re-running a playbook produces **zero** `changed` results on an
already-correct host.

- Prefer declarative modules over `command`/`shell`.
- When `command`/`shell` is unavoidable, you **must** add `changed_when:` and `failed_when:`
  and a `creates:`/`removes:` guard or a preceding check task. Never let a shell task report
  `changed` unconditionally.
- Never use `command` to do what a module does (no `command: systemctl restart`; use
  `ansible.builtin.systemd_service`).

### 2.3 Naming, structure, style
- Every play and task has a human-readable `name:`.
- Booleans are `true`/`false` (lowercase). YAML files start with `---`.
- 2-space indentation (enforced by `.editorconfig`/`.gitattributes`).
- Variables are `snake_case`; role-exported vars are prefixed with the role name.
- Pin collection versions in `collections/requirements.yml`. No floating `latest`.
- Code must pass `ansible-lint` (production profile) and `yamllint` before merge.

### 2.4 Error handling & advanced logic
Production playbooks (especially Rundeck-invoked ones) must include:
- `block`/`rescue`/`always` around risky multi-step operations.
- Pre-flight validation (`assert`) of required `extra_vars` before mutating anything.
- Explicit `serial:` / `max_fail_percentage:` for fleet-wide changes (rolling, not big-bang).
- `check_mode` safety: a task must behave sanely under `--check`.

## 3. Secrets & credentials

- **Never** hardcode secrets, connection strings, SSH keys, or certificates.
- Secrets are fetched at **runtime** from Azure Key Vault using
  `azure.azcollection.azure_keyvault_secret` (lookup) or
  `azure.azcollection.azure_rm_keyvaultsecret_info` (module). They must stay **in memory** —
  never `copy`/`template` a secret to disk, and never `debug:` a secret (`no_log: true`).
- Authentication to Azure uses Managed Identity (`auth_source: msi`) on Azure-hosted runners
  and Workload Identity / OIDC in GitHub Actions. Service-principal secrets are a last resort
  for legacy hosts (e.g. Windows 2012) and come from Key Vault, never from git.
- Anything matching `.copilotignore` (vault files, `*.pem`, `kubeconfig*`, `.env*`) must
  never be read, summarized, or reproduced in generated output.

## 4. Azure dynamic inventory rules

- Hosts are **never** hardcoded in static inventory. The source of truth is Azure Resource
  Manager via the `azure.azcollection.azure_rm` inventory plugin (`*.azure_rm.yml`).
- Grouping is derived from **Azure tags** only. The required tag taxonomy is:
  `Tenant`, `Environment`, `Role`, `OS`. Use `keyed_groups` for these and
  `conditional_groups` for OS-family / power-state logic.
- Group naming convention (see `inventory/`):
  `tenant_<aaa|abc|def|ghi>`, `env_<uat01..uat05|shared01|info01|hub01|hub02>`,
  `role_<nva|nginx|aks|db|...>`, `os_<windows|linux>`.
- Rundeck passes target scope as a node filter that maps to these groups (see
  `docs/architecture.md`). Generated playbooks target groups, never individual IPs.

## 5. Multi-tenant tagging & safety

- This is a shared-control-plane, multi-tenant estate (Hub `AAA` + spokes `ABC/DEF/GHI`).
  A playbook must **never** act across tenant boundaries implicitly. Always constrain `hosts:`
  to a tenant/env group, and `assert` the resolved host count is non-zero and within an
  expected bound before mutating.
- Tag every Azure resource Ansible creates with at minimum `Tenant`, `Environment`, `Role`,
  `ManagedBy: ansible`.
- Destructive operations (DLQ purge, node drain, disk truncate) must default to the safest
  behavior, support `--check`, and require an explicit confirmation `extra_var`.

## 6. Platform conventions

- Logging: structured JSON to the ELK endpoint defined in `inventory/group_vars/all.yml`.
  Compliance/drift playbooks POST results to ELK via `ansible.builtin.uri`.
- Kubernetes work uses `kubernetes.core`; cluster app state is owned by ArgoCD — Ansible
  bootstraps ArgoCD and triggers syncs, it does not `kubectl apply` app manifests directly.
- OS-family branching uses `ansible_facts['os_family']` / `ansible_facts['distribution']`,
  never hostname guessing. Windows version branching uses `ansible_facts['os_version']`.

## 7. When unsure

Prefer the official collection module documented for the current pinned version. Do not invent
module parameters. If a capability isn't covered by a maintained collection, write a guarded
`command`/`shell` task with full idempotency controls and a `# TODO` noting the gap.
