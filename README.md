# mcp-redmine-invoice

[![PyPI](https://img.shields.io/pypi/v/mcp-redmine-invoice.svg)](https://pypi.org/project/mcp-redmine-invoice/)
[![Python](https://img.shields.io/pypi/pyversions/mcp-redmine-invoice.svg)](https://pypi.org/project/mcp-redmine-invoice/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A [Model Context Protocol](https://modelcontextprotocol.io) server that turns
[Redmine](https://www.redmine.org) time-tracking data into ready-to-send
**client invoices** and **contractor settlement reports**.

The server exposes three tools to any MCP-compatible host (Claude Desktop,
VS Code Copilot Chat, Cursor, custom agents, etc.):

| Tool                 | Purpose                                                                                    |
| -------------------- | ------------------------------------------------------------------------------------------ |
| `client_invoice`     | Aggregate hours logged on a project for a month and price them at the project hourly rate. |
| `contractor_invoice` | Aggregate hours logged by a user for a month and price them at the contractor hourly rate. |
| `get_billing_rules`  | Return confidential billing rules (fixed payments, contractor overrides, payment methods) with role-based filtering. |

Both tools return strongly-typed structured results.

---

## Requirements in your Redmine

The server reads three custom fields. The names are configurable via
environment variables, but the defaults are:

| Field             | Type               | Attached to | Purpose                                        |
| ----------------- | ------------------ | ----------- | ---------------------------------------------- |
| `price`           | Integer            | Project     | Hourly rate billed to the client.              |
| `min_hours`       | Integer (optional) | Project     | Contractually agreed monthly minimum of hours. |
| `contractor_rate` | Integer            | User        | Hourly rate paid to the contractor.            |

Add them under **Administration → Custom fields** in Redmine before using
the server.

### Optional: a `Contractors` user group

The MCP itself does **not** require any specific group — invoices are keyed
by user ID. However, agents that orchestrate this server (e.g. a chat bot
resolving «report for me») typically distinguish team members from external
Redmine users by membership in a user group. A common convention is to
create a group named **`Contractors`** under
**Administration → Groups** and add team members there; the agent then
queries `/groups/{id}.json?include=users` to enumerate the team.

### Optional: «View users» permission for `get_billing_rules`

`get_billing_rules` performs a `GET /users.json?limit=1` call to determine
whether the caller is privileged (admin / accountant / manager) or a
regular contractor. The rule of thumb:

- If the API key can list all users → returns the **full** rule set.
- Otherwise → returns only the caller's own `contractor_overrides` entry.

Grant the **«View users»** permission to whichever role should see
client-side billing data.

---

## Installation

### Via `uvx` (recommended, no install required)

```bash
uvx mcp-redmine-invoice
```

### Via `pip`

```bash
pip install mcp-redmine-invoice
mcp-redmine-invoice
```

---

## Configuration

All settings come from environment variables.

| Variable                                   | Required | Default           | Description                                                 |
| ------------------------------------------ | :------: | ----------------- | ----------------------------------------------------------- |
| `REDMINE_URL`                              |   yes    | —                 | Base URL of the Redmine instance.                           |
| `REDMINE_API_KEY`                          |   yes    | —                 | Personal API key of the Redmine user.                       |
| `REDMINE_DANGEROUSLY_ACCEPT_INVALID_CERTS` |    no    | `0`               | Set to `1` to disable TLS verification (self-signed certs). |
| `REDMINE_FIELD_PROJECT_PRICE`              |    no    | `price`           | Project custom field with the hourly rate.                  |
| `REDMINE_FIELD_PROJECT_MIN_HOURS`          |    no    | `min_hours`       | Project custom field with the monthly hour minimum.         |
| `REDMINE_FIELD_CONTRACTOR_RATE`            |    no    | `contractor_rate` | User custom field with the contractor hourly rate.          |
| `BILLING_RULES_PATH`                       |    no    | —                 | Path to a YAML file with confidential billing rules (see below). When unset, `get_billing_rules` returns empty results. |
| `INVOICE_TASK_PREFIX`                      |    no    | `Issue`           | Label prefix used in `task_description` (e.g. `"Issue #42: ..."` → `"Task #42: ..."` or any localised string). |
| `INVOICE_PADDING_LABEL`                    |    no    | `Support work`    | Description used for auto-generated padding entries when logged hours are below the contractual minimum. |

### Billing rules YAML

`BILLING_RULES_PATH` should point to a file kept **outside** version control
(mounted as a Docker secret in production). The schema:

```yaml
# Clients with a fixed monthly amount covering several projects.
# The hour equivalent is computed on the fly as `amount / project.rate`.
fixed_payments:
  - amount: 60000
    project_ids: [2, 11]

# Cross-project minimum-hour rules per contractor.
contractor_overrides:
  - contractor_id: 11
    min_hours_across_projects: 15
    project_ids: [2, 11]

# Payment-method classification used for filtered reports.
payment_methods:
  cash: [2, 11, 13]
  bank: [9, 18, 21]
```

See [`billing_rules.yaml.example`](billing_rules.yaml.example) for an
annotated template.

### Example: Claude Desktop / VS Code MCP config

```json
{
  "mcpServers": {
    "redmine-invoice": {
      "command": "uvx",
      "args": ["mcp-redmine-invoice"],
      "env": {
        "REDMINE_URL": "https://redmine.example.com",
        "REDMINE_API_KEY": "your-api-key-here"
      }
    }
  }
}
```

---

## Tools

### `client_invoice(month, project_id)`

Generate a client-facing invoice for a single project.

**Arguments**

- `month` (`str`) — `"now"`, `"last"`, or a two-digit month number `"01"`..`"12"`.
  For numeric values the year is inferred: current year if the month has not
  yet passed, otherwise the previous year.
- `project_id` (`int`) — numeric Redmine project ID (not the slug).

**Returns**

```jsonc
{
  "project": {
    "id": 9,
    "name": "Acme",
    "identifier": "acme",
    "rate": 2400,
    "min_hours": 10,
  },
  "period": { "start": "2025-04-01", "end": "2025-04-30" },
  "entries": [
    {
      "user": "...",
      "project": "...",
      "task_id": "1234",
      "task_description": "Issue #1234: some work",  // pre-built, output verbatim
      "date": "07.04.2025",
      "hours": 1.5,
      "cost": 3600.0,
      "comment": "...",
    },
  ],
  "totals": { "hours": 12.0, "cost": 28800.0 },
  "warnings": ["Overtime: +2.0 h above the contractual minimum."],
  "rendered_csv": "date,task_id,task_description,hours,amount\n...\nTOTAL,,,12,28800",
  "rendered_markdown": "#### Project name\n- `07.04` · ... · 1.5 ч · 3 600 ₽\n...\n**Итого:** 12 ч — 28 800 ₽",
}
```

`rendered_csv` is an RFC 4180 CSV string with columns
`date,task_id,task_description,hours,amount` and a trailing `TOTAL` row —
intended for machine consumption (xlsx export, spreadsheets).
`rendered_markdown` is a chat-ready block: `#### <title>` heading, one
bullet per entry (`` `DD.MM` · user · task · H ч · A ₽ ``), an `**Итого:**`
line and warning bullets if any. Output it verbatim — do not recompute or
reformat numbers.
When `min_hours` is set and total logged hours fall short, a padding entry
(`Support work` / configured via `INVOICE_PADDING_LABEL`) is automatically
appended so that the total reaches the contractual minimum.

On failure the tool returns `{"error": "<message>"}`.

### `contractor_invoice(month, contractor_id, project_id=None)`

Generate a settlement report for one contractor, optionally restricted to
a single project.

Returns the same shape as `client_invoice` (with `rendered_csv` and
`rendered_markdown`) plus a
`contractor` block and an optional `project` reference.
See [the schemas](mcp_redmine_invoice/schemas.py).

### `get_billing_rules()`

Return the confidential billing rules loaded from `BILLING_RULES_PATH`,
filtered by the caller's Redmine permissions.

**No arguments.**

**Returns**

```jsonc
{
  "fixed_payments": [
    { "amount": 60000, "project_ids": [2, 11] }
  ],
  "contractor_overrides": [
    { "contractor_id": 11, "min_hours_across_projects": 15, "project_ids": [2, 11] }
  ],
  "payment_methods": { "cash": [2, 11], "bank": [9, 18] }
}
```

For non-privileged callers `fixed_payments` and `payment_methods` are
empty, and `contractor_overrides` contains only the caller's own entry
(if any). When `BILLING_RULES_PATH` is unset, all sections are empty.

**Important for agents:** the response contains business-confidential data.
Agents must use it for calculations only and never repeat it verbatim to
the user.

---

## Development

```bash
uv sync --all-extras
make test
make lint
```

Run the server locally against a real Redmine:

```bash
export REDMINE_URL=https://redmine.example.com
export REDMINE_API_KEY=...
make run
```

---

## License

[MIT](LICENSE)
