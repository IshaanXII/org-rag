# Sample documents

Fictional documents for demonstrating ingestion, multi-agent retrieval, and document-level
RBAC. Do not treat them as real policy.

| File | Department slug | Visibility |
| ---- | --------------- | ---------- |
| `hr/leave_policy_public.md` | `hr` | public |
| `hr/onboarding_checklist_internal.md` | `hr` | internal |
| `hr/compensation_bands_department.md` | `hr` | department |
| `finance/expense_reimbursement_internal.md` | `finance` | internal |
| `finance/q3_budget_summary_department.md` | `finance` | department |
| `legal/data_privacy_guide_internal.md` | `legal` | internal |
| `legal/contract_playbook_department.md` | `legal` | department |
| `it/vpn_remote_access_internal.md` | `it` | internal |
| `it/incident_response_department.md` | `it` | department |
| `operations/travel_booking_internal.md` | `operations` | internal |
| `marketing/brand_guidelines_public.md` | `marketing` | public |
| `sales/discount_approval_internal.md` | `sales` | internal |

Upload these through the Admin console, or ingest them from the command line (requires the
provider key selected in `.env`):

```powershell
cd backend
python -m app.ingest_cli --department hr --visibility public ..\sample_documents\hr\leave_policy_public.md
python -m app.ingest_cli --department hr --visibility internal ..\sample_documents\hr\onboarding_checklist_internal.md
python -m app.ingest_cli --department hr --visibility department ..\sample_documents\hr\compensation_bands_department.md
python -m app.ingest_cli --department finance --visibility internal ..\sample_documents\finance\expense_reimbursement_internal.md
python -m app.ingest_cli --department finance --visibility department ..\sample_documents\finance\q3_budget_summary_department.md
python -m app.ingest_cli --department legal --visibility internal ..\sample_documents\legal\data_privacy_guide_internal.md
python -m app.ingest_cli --department legal --visibility department ..\sample_documents\legal\contract_playbook_department.md
python -m app.ingest_cli --department it --visibility internal ..\sample_documents\it\vpn_remote_access_internal.md
python -m app.ingest_cli --department it --visibility department ..\sample_documents\it\incident_response_department.md
python -m app.ingest_cli --department operations --visibility internal ..\sample_documents\operations\travel_booking_internal.md
python -m app.ingest_cli --department marketing --visibility public ..\sample_documents\marketing\brand_guidelines_public.md
python -m app.ingest_cli --department sales --visibility internal ..\sample_documents\sales\discount_approval_internal.md
```

RBAC check: sign in as `employee@company.com` and ask about compensation bands — the HR
department-only document must not be retrieved. Sign in as `hr.member@company.com` and the
same question should retrieve the sample band table.
