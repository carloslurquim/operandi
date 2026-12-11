# Security Policy

## Reporting a vulnerability

Do not disclose suspected vulnerabilities in a public issue.

Use GitHub's **Private vulnerability reporting** feature when enabled for the repository.
Otherwise, contact the repository owner privately through GitHub and include:

- A concise description of the issue.
- The affected version, branch, or commit.
- Reproduction steps or a proof of concept that does not access third-party data.
- The potential impact and any suggested mitigation.

Allow reasonable time for investigation and a coordinated fix before public disclosure. Do not
include real credentials, personal data, or unrelated third-party information in a report.

## Scope

Reports should concern Operandi's code, configuration, or release artifacts maintained by this
repository. Operandi runs user-supplied Python callables in the host process, not in a sandbox.
Callers are responsible for their actions' behavior and permissions.
