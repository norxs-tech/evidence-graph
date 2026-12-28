# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.2 and later | Yes |
| before 0.1.2 | No. These versions are withdrawn, see [CHANGELOG.md](CHANGELOG.md) |

## Reporting a vulnerability

Please do not open a public issue.

| Channel | Address |
|---|---|
| Email | security@norxs.com, subject prefix `[SECURITY]` |
| GitHub | *Security* tab, *Report a vulnerability* |

Helpful are the version or commit, the function, the steps to reproduce it, and what an attacker
gains. Say whether you want to be named.

| Phase | Target |
|---|---|
| Confirmation of receipt | 2 business days |
| First assessment | 10 business days |
| News about the progress | every 14 days |
| Correction or measure for critical and high severity | 90 days after the assessment |
| Publication | agreed with the reporter |

## What is of interest here

- A change that leaves `evidence-graph check` without a finding although a result depends on it
- A result that is accepted although a test has failed, was skipped or is older than the code
- Input that makes the tool read or write outside the project directory, start a program, or run
  without end

The lock file is not signed. Whoever can commit can edit it; this is described in the README.
