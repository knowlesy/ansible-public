Act as a Principal Platform Engineer and Ansible Architect. I am migrating my company from a masterless Puppet 6 setup to a centralized Ansible GitOps workflow orchestrated by Rundeck. I need you to generate a comprehensive Proof of Concept (PoC) repository from scratch.

Do not explain the concepts to me; instead, output the exact file structure, configuration files, playbooks, and roles based on the following environment and constraints.

1. Environment & Architecture Context

    Cloud Provider: 100% Azure (except for Mac/Windows user laptops). Strict Hub and Spoke network topology.

    Clients/Tenants: AAA (Internal Hub), ABC, DEF, GHI (Spokes).

    Environments per Client: UAT 01-05, Shared 01, Info 01. AAA has Hub 01 and Hub 02.

    OS Fleet: Windows Server 2012 (legacy, migrating off), Windows Server 2025, Ubuntu 22/24, CentOS, Arch Linux.

    Infrastructure Components: Linux NVAs (routing/firewalls), Nginx (web interfaces/reverse proxies), Azure Kubernetes Service (AKS), ArgoCD (GitOps for K8s), ELK/Kibana (hosted in AKS for all logging), Azure Service Bus, PostgreSQL, External MongoDB, Azure Key Vaults (AKV), Storage Accounts.

    Auth: Microsoft Entra ID.

    Execution Engine: Rundeck.

    CI/CD: GitHub Actions and Argo CD

2. Output Requirements

Please generate the code and content for the following files and directories. Break your response down file-by-file so I can easily copy the code into my repository.

Phase 1: Repository Configuration & AI Guardrails

    .copilotignore: Exclude sensitive variable files and credential paths.

    .github/copilot-instructions.md: AI instructions enforcing Ansible best practices, Fully Qualified Collection Names (FQCNs), Azure dynamic inventory rules, idempotency, and multi-tenant tagging standards.

    ansible.cfg: Best practice base configuration prioritizing execution speed (pipelining, facts caching), SSH/WinRM connection tuning, and structured JSON logging.

    collections/requirements.yml: Include necessary Azure, Kubernetes, Windows, PostgreSQL, MongoDB, and Linux community collections.

    docs folder containing configuration for this 

Phase 2: Inventory & Variables (Dynamic Azure Setup)

    inventory/group_vars/all.yml: Global variables (Internal DNS, NTP, ELK endpoints).

    inventory/client_abc_spoke/azure_rm_abc.yml: An Azure Dynamic Inventory plugin configuration that groups hosts dynamically based on Azure tags (Environment, Role, OS, Tenant).

    inventory/client_abc_spoke/group_vars/uat.yml: Specific variable overrides for the UAT environments.

Phase 3: Playbooks & Rundeck Job Definitions (The Core Runbooks)

Create robust, production-grade playbooks categorized by our target Rundeck RBAC user personas. Include advanced logic (error handling, dynamic loops, and conditionals).

Platform Engineering & Provisioning Jobs:

    playbooks/platform/onboard-tenant-spoke.yml: A playbook to bootstrap a new tenant environment (e.g., handling specific code config in TF deployments IE deploy X then Y then modify X to deploy z utilising argo cd as the deployment mechanism, configuring ELK log forwarders, and registering the cluster with ArgoCD, populating a varity of repos config with new env configs).

    playbooks/platform/aks-node-drain-reboot.yml: Safely cordon, drain, and reboot AKS worker nodes for OS-level patching, followed by uncordon verification.

    Here is a list of Platform Engineering jobs you can automate with Ansible, tailored to your specific environment and categorized for clarity.
OS Fleet Management

    Windows 2012 Configuration Extraction: Audit and extract legacy configurations, scheduled tasks, and IIS settings to accelerate your migration off Windows Server 2012.

    Windows Server 2025 Bootstrapping: Standardize base configurations, active directory domain joins, and monitoring agents on your new Windows Server 2025 instances using winrm or OpenSSH.

    Cross-Distribution Linux Patching: Automate kernel updates, security patching, and package management simultaneously across Ubuntu, CentOS, and Arch Linux using their respective package manager modules (apt, yum/dnf, pacman).

    SSH Key Rotation: Enforce security compliance by automatically rotating SSH keys and managing sudoers files across the entire Linux fleet.

Infrastructure & Networking

    Linux NVA Routing & Firewall Management: Ensure consistent routing tables and iptables/firewalld rule deployments across your Linux Network Virtual Appliances.

    Nginx Virtual Host Templating: Deploy dynamic Nginx reverse proxy configurations using Jinja2 templates whenever new web interfaces or backend services are introduced.

    Automated Certificate Rotation: Orchestrate the renewal of SSL/TLS certificates and automatically restart the Nginx services across your fleet to apply them.

Kubernetes & GitOps (AKS & ArgoCD)

    AKS Cluster Provisioning: Use the azure.azcollection to automate the creation of Azure Kubernetes Service clusters, node pools, and associated virtual networks.

    ArgoCD Bootstrapping: Apply the initial ArgoCD manifests to newly created AKS clusters and configure the connection to your GitOps repositories so ArgoCD can take over application deployments.

    Kubeconfig Distribution: Securely retrieve AKS credentials and distribute the kubeconfig files to authorized jump servers, CI/CD runners, or developer environments.

Data, Messaging & Storage

    PostgreSQL User Management: Automate the creation of database users, roles, and access privileges for new applications requiring a database backend.

    MongoDB Backup Automation: Trigger scheduled database dumps on your external MongoDB instances and automatically push the backup archives to an Azure Storage Account.

    Azure Service Bus Provisioning: Programmatically define and deploy new namespaces, topics, queues, and subscriptions for your messaging infrastructure.

    Storage Account Lifecycle Policies: Enforce tiering and retention policies on Azure Storage Accounts to automatically move older logs or backups to cold storage.

Security & Observability

    Azure Key Vault Secret Injection: Retrieve secrets securely from AKV and inject them as environment variables or configuration files into legacy VMs (like Windows 2012) that cannot natively use Azure Managed Identities.

    Elasticsearch Index Management: Use Ansible's uri module to interact with the ELK API to create standard Index Lifecycle Management (ILM) policies and data streams for logs originating from AKS.

    Kibana Dashboard Provisioning: Automate the import of standardized saved searches, visualizations, and dashboards into Kibana via its REST API so logging views are ready for developers immediately.

SRE & Operations Jobs:

    playbooks/sre/nva-route-management.yml: Add or remove specific CIDR blocks to the Linux NVAs (iptables/iproute2) with strict pre- and post-validation checks.

    playbooks/sre/postgres-maintenance.yml: Run targeted VACUUM ANALYZE on PostgreSQL databases based on performance degradation alerts.

    playbooks/sre/purge-service-bus-dlq.yml: Clear out Dead Letter Queues on Azure Service Bus during message-processing incidents.

Developer & QA Self-Service Jobs:

    playbooks/self-service/restart-nginx-upstream.yml: Safely drain current connections and restart Nginx upstream services without dropping active user traffic.

    playbooks/self-service/deploy-test-data-mongodb.yml: Seed external MongoDB instances with sanitized datasets specifically for UAT testing environments.

    playbooks/self-service/trigger-argocd-sync.yml: Force an immediate ArgoCD sync for specific K8s namespaces, bypassing standard polling intervals for rapid testing.

Performance Testers Jobs:

    playbooks/perf-test/toggle-debug-logging.yml: Temporarily elevate log levels to DEBUG on Nginx and AKS pods, including an automatic rollback mechanism after a specified timeframe.

Automated Remediation (Triggered via Webhooks):

    playbooks/remediation/clear-nva-disk.yml: Triggered by ELK webhooks when an NVA disk hits 90%; safely truncates rotated logs.

Rundeck Configuration:

    rundeck/jobs.yaml: A declarative Rundeck job configuration file importing ALL the playbooks listed above. Properly map the inputs, cascading options, required parameters, and node filters based on the dynamic inventory tags.

Phase 4: Core Roles

Provide the tasks/main.yml for the following roles, demonstrating expert-level handling of our tech stack:

    roles/base_windows/tasks/main.yml: Differentiate configuration between Windows 2012 (e.g., implementing legacy TLS 1.2 registry fixes) and Windows 2025 (configuring native OpenSSH).

    roles/base_linux/tasks/main.yml: Use ansible_facts to apply base hardening consistently across Ubuntu (apt), CentOS (yum), and Arch (pacman).

    roles/azure_nva/tasks/main.yml: Configure IP forwarding and stateful iptables routing for the Linux firewalls.

Phase 5: Documentation

    docs/architecture.md: A detailed architectural breakdown of how Rundeck passes target parameters to Ansible using the Azure Dynamic Inventory based on Hub/Spoke tags.

    docs/runbooks/developer-self-service.md: A concise, step-by-step guide for QA and Software Devs on how to securely trigger their specific ad-hoc Rundeck jobs.

Phase 6: ISO 27001 Configuration Drift & Audit Logging

Because Ansible doesn't run a continuous agent, we must use Rundeck to schedule automated "Check Mode" runs to detect unauthorized drift.

    playbooks/compliance/drift-detection.yml: A playbook executed with --check and --diff flags. If any tasks report a "changed" state, it must fail the job and send a formatted alert payload to our ELK stack via the uri module.

    rundeck/iso27001-audit.yaml: A declarative Rundeck job config that runs drift-detection.yml every 4 hours. Include log forwarding configurations to push Rundeck execution histories (user ID, job run, timestamp, outcome) to ELK for access control auditing.

Phase 7: CIS Level 1 Hardening & Secret Management

    collections/requirements.yml: Update the previous requirements file to explicitly include the devsec.hardening or ansible-lockdown collections for CIS Level 1.

    playbooks/compliance/cis-level1-audit.yml: A playbook calling the CIS hardening roles, utilizing tags to enforce only Level 1 controls. Configure this to run in dry-run/audit mode to assess impact on the legacy Windows 2012 servers before enforcement.

    roles/nginx_ingress/tasks/main.yml: Demonstrate advanced Azure Key Vault integration. Use the azure.azcollection.azure_rm_keyvaultsecret_info module to fetch SSL certificate strings directly into memory. Configure Nginx without the secret ever touching the physical disk or the Git repository.

    docs/compliance-strategy.md: A markdown document explaining how this repository satisfies ISO 27001 Control 8.9 (Configuration Management) through GitHub Actions peer review, Rundeck automated drift detection, and AKV dynamic runtime secret fetching.