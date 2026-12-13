# VPN and Remote Access

> SAMPLE DOCUMENT for demonstration. System names are fictional.

**Owner:** Information Technology  
**Visibility:** Company-internal (all employees)

## Eligibility

All employees and approved contractors may request remote access. Access is granted to
specific systems based on role, not as a blanket permission.

## Request process

1. Open the IT service portal and choose **Access > VPN**.
2. Provide the business justification, expected duration, and manager approval.
3. IT provisions the account within 2 business days.
4. Enroll in multi-factor authentication before the first login.

## Supported clients

- Windows: corporate VPN client version 7.4 or later
- macOS: corporate VPN client 7.4 or later
- iOS and Android: mobile VPN profile installed from the device management portal

Personal devices must meet the endpoint standard: full-disk encryption, automatic screen
lock, current operating-system security patches, and an approved antivirus where applicable.

## Connecting

1. Launch the VPN client and select the region closest to you.
2. Authenticate with your company credentials and approve the MFA prompt.
3. Confirm the status shows **Connected – compliant** before opening internal systems.

## Troubleshooting

- **Authentication loop:** re-enroll MFA in the identity portal, then retry.
- **Connected but no access:** check that the requested application is in your access bundle.
- **Certificate error:** restart the VPN client to refresh certificates at least weekly.
- **Lost device:** report immediately to Security Operations so sessions can be revoked.

## Prohibited use

Do not split-tunnel confidential traffic, share credentials, or use VPN accounts
concurrently on more than two devices. Repeated failed logins trigger a temporary lockout.

For department-only runbooks, ask the IT service desk. General remote-access questions can be
answered by the OrgRAG IT agent.
