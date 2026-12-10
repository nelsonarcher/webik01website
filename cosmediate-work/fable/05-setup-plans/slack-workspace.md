# Slack workspace setup

Asana: 1205154513158853 "Create Slack Account for Cosmediate PH1"
(subtasks: Slack account using cosmediate domain, Invite users, RBAC)
Not executed: no workspace was created.

Note: the ticket text calls Cosmediate "a cosmetic products company". That is wrong (it is a clinic
marketplace); fix the description when closing the ticket.

## 1. Recommendation

- Start on **Slack Free** if the team is under about 8 people and can live with 90 days of history and
  10 app integrations. Move to **Pro** (about EUR 6.75 per user/month billed annually) when either the
  history limit hurts or external partners need to be guests (guests and unlimited apps need Pro).
- SAML SSO and data residency are higher-tier features (Business+ and up; confirm with Slack). Not
  needed now. Use "Sign in with Google" restricted to the cosmediate.nl domain if the team has Google Workspace.
- Asana already holds tasks. Slack is for conversation; decisions go back into Asana.

## 2. Step list

Setting names are written from memory of Slack's admin pages; some permission settings differ per plan.

Subtask "Slack account using cosmediate domain":
1. Create the workspace from a role address on the domain (e.g. it@cosmediate.nl) so ownership is not tied to a person.
   Name: `Cosmediate`, URL: `cosmediate.slack.com`.
2. Settings > Permissions > Joining: allow sign-up only for `@cosmediate.nl` addresses. Everyone else comes in by invitation.
3. Authentication: require two-factor authentication workspace-wide (available on all plans).
4. Add a second Workspace Owner/Admin so there is no single point of failure. Store recovery codes in the password manager.

Channels (prefix convention):

| Channel | Purpose | Type |
|---|---|---|
| `#general` | Announcements only; posting limited to admins | public |
| `#team-chat` | Day-to-day talk | public |
| `#product` | Product and design discussion, Figma links | public |
| `#dev` | Engineering | public |
| `#dev-alerts` | Deploys, uptime, error alerts (integrations only) | public |
| `#clinics-sales` | Clinic acquisition, onboarding status | public |
| `#support-alerts` | Zendesk urgent tickets and SLA breaches | public |
| `#marketing-content` | Content, SEO, community | public |
| `#research` | Market and competitor findings | public |
| `#legal-privacy` | AVG, medical-advertising questions | private |
| `#founders` | Finance, hiring | private |
| `#ext-<partner>` | One per agency/freelancer, with guests | private |

Subtask "Invite users":
5. Invite by e-mail with the right role at invite time. Ask everyone to set full name, role and photo.
6. Pin a short "how we use Slack" note in `#general`: threads for replies, decisions recorded in Asana,
   no patient or customer personal data in Slack, no passwords or API keys in Slack.

Subtask "RBAC":

| Role | Who | Can do |
|---|---|---|
| Primary Owner | Founder (role mailbox) | Billing, delete workspace, transfer ownership |
| Owner / Admin | Second founder or tech lead | Manage members, apps, settings |
| Member | Employees | All public channels; private by invitation |
| Multi-channel guest (Pro) | Agencies, long-term freelancers | Only the channels they are added to |
| Single-channel guest (Pro) | One-off contractors | One channel; set an expiry date |

Settings to change from the defaults:
- Who can create public channels: members. Private channels: members. Who can archive: admins.
- Who can invite: admins only. Guest invitations always with an end date.
- App management: **require admin approval for apps**; allowlist Asana, Google Drive, Google Calendar,
  Zendesk, GitHub/GitLab, the uptime monitor. Slack Free allows 10 apps, so pick deliberately.
- `@channel` / `@everyone` in `#general`: admins only.
- Message and file retention: keep default on Free (90-day visibility). On Pro set a retention policy:
  messages 2 years, `#support-alerts` and `#dev-alerts` 90 days.
- Disable public file-link sharing.
- Email display in profiles: off for guests.

Integrations (first four):
1. Asana: task links unfurl; create a task from a message.
2. Zendesk: notifications to `#support-alerts`.
3. Git hosting + CI: to `#dev-alerts`.
4. Uptime monitor for cosmediate.nl and support.cosmediate.nl: to `#dev-alerts`.

## 3. AVG/GDPR and security

- Slack is a processor: accept Slack's DPA (part of the terms; download and file it), list Slack in the
  processing register. Data is stored in the US by default; EU residency is a paid option.
- Rule: no health-related customer data and no clinic patient data in Slack. Link to the Zendesk ticket instead.
- Offboarding checklist: deactivate the account the same day, transfer file ownership, remove from
  guest channels, rotate any secrets the person could have seen.
- Quarterly: review members, guests and installed apps.

## 4. Training (30 minutes, optional)

Threads, mentions, notification schedule, huddles, search, saving items, when to use Asana instead.

## 5. Open decisions

1. Free or Pro at start (driven by: are there external guests now?).
2. Who is Primary Owner and second admin.
3. Is there a Google Workspace on cosmediate.nl to use for sign-in.

## Sources

- Pricing: https://www.salesforce.com/slack/pricing/ ; https://www.salesforce.com/de/slack/pricing/
- Data residency: https://slack.com/blog/news/intl-uk-introducing-data-residency-for-slack
