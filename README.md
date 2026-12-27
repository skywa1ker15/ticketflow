# TicketFlow

TicketFlow is a lightweight IT service desk dashboard for logging, triaging, and tracking internal support requests.

I built it as a small end-to-end project to practise the parts of an IT support workflow that are easy to describe but worth demonstrating: capturing useful ticket details, prioritising work, keeping an audit trail of notes, and giving a support team a quick view of what needs attention.

## What it does

- Create support tickets with a requester, category, priority, subject, and description.
- Track tickets through `Open`, `In Progress`, `Waiting`, and `Resolved` states.
- Add timestamped internal notes to a ticket.
- Search by subject, requester, ticket number, or description.
- Filter the queue by status, priority and overdue tickets.
- Track an SLA for every ticket.
- Show a small dashboard with queue totals and an average time-to-resolution metric.
- Expose a read-only JSON endpoint for integrations or reporting.
- Store data locally in SQLite, so the project is easy to run and demo.

## Screenshots

![Ticket queue with an overdue critical ticket](docs/queue.png)

![Ticket page with SLA and notes](docs/ticket.png)

## SLA timers

Each ticket has a time limit set by its priority, counted from when it was logged:

| Critical | High | Medium | Low |
|---|---|---|---|
| 4 hours | 8 hours | 24 hours | 72 hours |

The queue shows the time left, warns in the last quarter, and can be filtered to overdue tickets only. Limits run around the clock and do not pause while a ticket is waiting. Change them in `SLA_HOURS` in `app.py`.

## Tech stack

- Python 3.11+
- Flask
- SQLite
- Jinja templates
- Vanilla JavaScript and CSS
- `unittest` for automated tests

The frontend deliberately uses plain HTML, CSS, and JavaScript. For a project this size, that keeps the deployment simple and makes the user flow easy to inspect.

## Run it locally

```powershell
git clone https://github.com/skywa1ker15/ticketflow.git
cd ticketflow

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python seed.py
flask --app app run --debug
```

Open <http://127.0.0.1:5000> in your browser.

On macOS or Linux, activate the virtual environment with:

```bash
source .venv/bin/activate
```

If you start the app without running `seed.py`, the database is created automatically and the dashboard starts empty.

## Run the tests

```powershell
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database, so they do not change your local demo data.

## Project structure

```text
ticketflow/
├── app.py                 # Flask application and routes
├── schema.sql             # SQLite schema and indexes
├── seed.py                # Optional demo data loader
├── requirements.txt
├── .github/workflows/tests.yml
├── docs/                  # Screenshots
├── static/
│   ├── app.js
│   └── style.css
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── new_ticket.html
│   ├── ticket_detail.html
│   └── 404.html
└── tests/
    └── test_app.py
```

## API

`GET /api/tickets` returns the current ticket queue as JSON.

Optional query parameters:

- `q` — search text
- `status` — `Open`, `In Progress`, `Waiting`, or `Resolved`
- `priority` — `Low`, `Medium`, `High`, or `Critical`
- `sla` — `overdue`

Example:

```text
http://127.0.0.1:5000/api/tickets?status=Open&priority=High
```

The endpoint intentionally stays read-only. A future version could add authentication and a write API for integrations with monitoring tools.

## GitHub Actions

The repository includes a small CI workflow that runs the test suite against Python 3.11, 3.12, and 3.13 on pushes and pull requests to `main`.

## Design notes

### Why SQLite?

SQLite keeps the first version portable and removes setup friction for someone reviewing the project. The schema has indexes on the fields used by the queue filters, which keeps the access pattern clear if the sample data grows.

### Why no user accounts yet?

Authentication is important for a production service desk, but it would add a lot of surface area before the core workflow was proven. The project currently focuses on the ticket lifecycle. The roadmap below describes how I would add access control next.

### Operational thinking

The ticket form asks for a reproducible description and the expected impact instead of only a free-text “problem” field. Notes are separate from the original request so that the initial report remains intact while support work is documented over time.

## Roadmap

- Add user accounts and role-based access for agents and requesters.
- Count SLA time in business hours, and pause it while a ticket is waiting.
- Add file attachments for screenshots and log files.
- Add email notifications when a ticket changes state.
- Add Docker support and a production deployment guide.
- Add a small reporting page for category and resolution-time trends.

## License

This project is available under the MIT License. See [LICENSE](LICENSE).
