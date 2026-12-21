# EELP Naming Conventions

These conventions apply to every artefact in this repository and are enforced by `tests/validate.py` where marked (V).

## SharePoint

| Object | Convention | Example |
|---|---|---|
| Custom column internal name (V) | `Eelp` + PascalCase. Never reuse a built-in name such as `JobTitle`, `Department`, `StartDate` or `TaskStatus`. | `EelpLeaveStatus` |
| Column display name | Title Case, business wording, unique within a list | `Leave Status` |
| List title (V) | Plural business noun in Title Case | `Leave Requests` |
| List URL | `Lists/` + PascalCase title without spaces | `Lists/LeaveRequests` |
| Content type | `EELP` + singular list noun | `EELP Leave Request` |
| Column group | `EELP Columns` | |
| Choice values | Title Case labels; technical stage values in PascalCase | `Checked In`, `ManagerNotified` |

Provisioning rules learned from a live tenant deployment (V): every `pnp:FieldRef` inside `pnp:Lists` carries `DisplayName`; no `pnp:FieldRef` inside `pnp:ContentTypes` carries `DisplayName`.

## Dataverse

| Object | Convention | Example |
|---|---|---|
| Publisher prefix | `eelp` | |
| Table logical name | `eelp_` + lowercase singular noun | `eelp_leaverequest` |
| Table display name | `EELP` + singular noun; plural display name `EELP` + list title | `EELP Leave Requests` |
| Column logical name | `eelp_` + lowercase of the SharePoint name without the `Eelp` prefix | `eelp_leavestatus` |
| Column display name | Identical to the SharePoint display name (used by Power Fx) | `Leave Status` |

## Power Apps

See section 1 of `app/app-spec.md`: screens `scr`, controls by type prefix and screen suffix, collections `col`, variables `var`.

## Power Automate

| Object | Convention | Example |
|---|---|---|
| Flow display name | `EELP` + process name | `EELP Leave Approval` |
| Scopes (V) | `Scope_Main`, `Scope_Catch`, then `Terminate_Failed` | |
| Actions | Verb_Object in PascalCase with underscores | `Send_Manager_Action_Notification` |
| Parameters | PascalCase business names | `FinanceMailbox` |

## Repository

| Path | Content |
|---|---|
| `tools/` | Generators. `schema.py` is the single source of truth. |
| `template/`, `dataverse/`, `flow/`, `app/` | Generated deliverables. Do not edit by hand. |
| `scripts/` | PowerShell deployment and sample data scripts |
| `tests/` | `validate.py` |
| `docs/` | QA report and conventions |

## Language

User-facing text uses formal, professional English: complete sentences, no abbreviations in messages, no informal wording. Messages state the condition and the required action. The Indonesian manual uses the formal register (Anda, bukan kamu; kalimat baku).
