# Security Incident Response Runbook

> SAMPLE DOCUMENT for demonstration. Fictional internal runbook.

**Owner:** Information Technology (Security Operations)  
**Visibility:** Department-only (IT members and administrators)

## Severity levels

| Severity | Definition | Response target |
| -------- | ---------- | --------------- |
| SEV-1 | Confirmed breach of customer or employee data, or production outage affecting all users | 15 minutes |
| SEV-2 | High-risk malware, privileged account compromise, major degradation | 30 minutes |
| SEV-3 | Isolated compromise, suspicious activity requiring investigation | 4 hours |
| SEV-4 | Low-risk policy violation or phishing attempt reported by a user | Next business day |

## First 30 minutes

1. Open an incident channel and assign an incident commander.
2. Contain the blast radius: disable compromised accounts, isolate hosts, rotate credentials.
3. Preserve forensic evidence before rebuilding systems.
4. Notify the DPO and Legal for any suspected personal-data involvement.
5. Send the first stakeholder update within 30 minutes of declaring SEV-1 or SEV-2.

## Communications

- Internal updates every 60 minutes for SEV-1, every 4 hours for SEV-2.
- External communications are owned by Legal and Corporate Communications.
- Never speculate about root cause or attribution in written updates.

## Post-incident

- Complete the post-incident review within 5 business days.
- Track corrective actions to closure in the risk register.
- Update detection rules and this runbook as needed.

## Contact matrix

- Incident hotline: published in the IT on-call directory
- Security Operations lead: on-call rotation
- DPO: Legal directory
- After-hours escalation: duty manager phone tree

This runbook is department-only. Never paste customer data, credentials, or forensic artifacts
into chat tools.
