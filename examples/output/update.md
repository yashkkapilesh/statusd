# Enterprise SSO is red; 9 items shipped this week

Across 5 workstreams in Linear, Jira, GitHub and Slack, 23 Nov to 30 Nov 2026: 9 items shipped, 5 started, 1 newly blocked, 2 slipped and 4 new risks. Overall signal: red.

![status: red, 9 shipped](https://img.shields.io/badge/status-red%20%C2%B7%209%20shipped-red)

| Signal | Workstream | Shipped | Started | Blocked | Slipped | Points | Target |
|---|---|--:|--:|--:|--:|--:|---|
| Red | Enterprise SSO | 1 | 1 | 1 | 1 | 10 | 15 Dec |
| Amber | Mobile offline mode | 2 | 0 | 0 | 0 | 4 | 22 Dec |
| Amber | Usage-based billing | 1 | 1 | 0 | 1 | 3 | 15 Jan |
| Green | Bulk export | 4 | 1 | 0 | 0 | 0 | 11 Dec |
| Green | Onboarding checklist | 1 | 2 | 0 | 0 | 0 |  |

## Exec

Red: 9 shipped, 5 started, 1 newly blocked and 2 slipped across 5 workstreams.  
Shipped: SCIM user provisioning (Enterprise SSO) and Scheduled CSV exports (Bulk export), plus 7 more.  
Risk: Enterprise SSO is red: PLAT-204 is newly blocked and the 15 Dec target is at risk (forecast 18 Jan). Ask: help unblock PLAT-204.  

## Engineering

### Enterprise SSO: red

- Shipped: PLAT-201 SCIM user provisioning
- Started: PLAT-207 SAML login for Microsoft Entra ID
- Newly blocked: PLAT-204 SAML login for Okta tenants: Okta integration network app review (submitted 18 Nov)
- Slipped: PLAT-204 SAML login for Okta tenants, due 2 Dec → 16 Dec (+14 days)
- Added: PLAT-212 SSO events in the admin audit log
- Added: PLAT-215 Rotate SAML signing certificates automatically
- Added: PLAT-213 SSO setup guide for workspace admins
- Raised in #proj-sso, 27 Nov: “Heads up: the Okta app review is taking longer than expected. The Acme pilot is at risk for the 15th, we probably won't make it with Okta.”
- Raised in #cs-escalations, 28 Nov: “Acme asked again about SSO timing. Their renewal is in January and they are worried about the Okta delay. Contact: [email], [phone].”
- Forecast: about 18 Jan at this week's pace (target 15 Dec)
- Flag: Red, 10 points (newly blocked +3, target at risk +3, risk signal +2, scope growth +1, slipped +1)

### Mobile offline mode: amber

- Shipped: mobile#224 Resolve conflicts when two devices edit one booking
- Shipped: mobile#227 Sync status indicator in the app header
- Added: mobile#230 Background sync drains battery on Android 15
- Added: mobile#231 Offline access to booking attachments
- Added: mobile#233 Offline support for recurring events
- Still blocked: mobile#209 Crash when opening a cached day view: Expo SDK 52 upgrade, which lands with the platform release
- Stalled: mobile#219 feat: local SQLite cache for calendar views, no update since 18 Nov
- Raised in #eng-mobile, 27 Nov: “mobile#230 battery drain on Android 15 got escalated by two enterprise customers, looking at it Monday.”
- Forecast: about 21 Dec at this week's pace (target 22 Dec)
- Flag: Amber, 4 points (risk signal +1, scope growth +1, stalled +1, still blocked +1)

### Usage-based billing: amber

- Shipped: BILL-88 Metering service for API calls
- Started: BILL-90 Usage dashboard for workspace admins
- Slipped: BILL-91 Migrate plans to Stripe metered prices, due 4 Dec → 18 Dec (+14 days)
- Overdue: BILL-93 Invoice preview with usage line items, was due 27 Nov
- Tools disagree: BILL-88 is “Done” in Linear, but PR web#492 is still in review.
- Raised in #billing-v2, 26 Nov: “Finance raised a concern: the Stripe migration needs legal review of the new terms before we switch existing customers. Could delay BILL-91 by two weeks.”
- Forecast: about 28 Dec at this week's pace (target 15 Jan)
- Flag: Amber, 3 points (overdue +1, risk signal +1, slipped +1)

### Bulk export: green

- Shipped: ENG-149 Large exports time out above 50k rows
- Shipped: ENG-142 Scheduled CSV exports (PR web#481)
- Shipped: ENG-145 Export audit log for admins (PR web#486)
- Shipped: ENG-150 Move export jobs to the new job queue
- Started: ENG-147 Export bookings to Google Sheets
- Tools disagree: ENG-151 is still “In Review” in Linear, but PR web#490 merged on 28 Nov.
- Forecast: about 6 Dec at this week's pace (target 11 Dec)

### Onboarding checklist: green

- Shipped: GRO-61 Checklist step: connect your calendar
- Started: GRO-66 Checklist reappears after it is dismissed
- Started: GRO-65 Track checklist funnel events
- Descoped: GRO-64 Confetti when the checklist is complete (Todo → Canceled)

## Sales and CS

### Now available

- SCIM user provisioning (Enterprise SSO)
- Scheduled CSV exports (Bulk export)
- Export audit log for admins (Bulk export)
- Checklist step: connect your calendar (Onboarding checklist)
- Resolve conflicts when two devices edit one booking (Mobile offline mode)
- Sync status indicator in the app header (Mobile offline mode)
- Fix for “Large exports time out above 50k rows” (Bulk export)

### Later than planned

- SAML login for Okta tenants: now expected 16 Dec (was 2 Dec)
- Enterprise SSO: the 15 Dec date is at risk; hold off on committing dates to customers until next week's update
- Confetti when the checklist is complete: taken out of the current plan

### Being worked on

- SAML login for Microsoft Entra ID (in progress)
- Usage dashboard for workspace admins (in progress)
- Export bookings to Google Sheets (in progress)
- Fix for “Checklist reappears after it is dismissed” (in progress)
- SAML login for Okta tenants (delayed by a dependency)

### Not listed

- 4 internal changes (infrastructure, refactors, tooling) with no customer impact.

## Where the tools disagree

- BILL-88 is “Done” in Linear, but PR web#492 is still in review.
- ENG-151 is still “In Review” in Linear, but PR web#490 merged on 28 Nov.

<sub>Generated locally by [statusd](https://github.com/yashkkapilesh/statusd). Same exports in, same update out.</sub>
