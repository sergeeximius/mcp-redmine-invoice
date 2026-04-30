# mcp-redmine-invoice

[![PyPI](https://img.shields.io/pypi/v/mcp-redmine-invoice.svg)](https://pypi.org/project/mcp-redmine-invoice/)
[![Python](https://img.shields.io/pypi/pyversions/mcp-redmine-invoice.svg)](https://pypi.org/project/mcp-redmine-invoice/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A [Model Context Protocol](https://modelcontextprotocol.io) server that turns
[Redmine](https://www.redmine.org) time-tracking data into ready-to-send
**client invoices** and **contractor settlement reports**.

The server exposes two tools to any MCP-compatible host (Claude Desktop,
VS Code Copilot Chat, Cursor, custom agents, etc.):

| Tool                 | Purpose                                                                                    |
| -------------------- | ------------------------------------------------------------------------------------------ |
| `client_invoice`     | Aggregate hours logged on a project for a month and price them at the project hourly rate. |
| `contractor_invoice` | Aggregate hours logged by a user for a month and price them at the contractor hourly rate. |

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
      "date": "07.04.2025",
      "hours": 1.5,
      "cost": 3600.0,
      "comment": "...",
    },
  ],
  "totals": { "hours": 12.0, "cost": 28800.0 },
  "warnings": ["Overtime: +2.0 h above the contractual minimum."],
}
```

On failure the tool returns `{"error": "<message>"}`.

### `contractor_invoice(month, contractor_id, project_id=None)`

Generate a settlement report for one contractor, optionally restricted to
a single project.

Returns the same shape as `client_invoice` plus a `contractor` block and
an optional `project` reference. See [the schemas](mcp_redmine_invoice/schemas.py).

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
