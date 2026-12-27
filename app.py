from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BASE_DIR / "data" / "ticketflow.db"

STATUSES = ("Open", "In Progress", "Waiting", "Resolved")
PRIORITIES = ("Low", "Medium", "High", "Critical")
CATEGORIES = ("Hardware", "Software", "Access", "Network", "Other")

# Hours allowed to resolve a ticket, counted from when it was logged.
SLA_HOURS = {"Critical": 4, "High": 8, "Medium": 24, "Low": 72}
# A ticket is "due soon" once less than this share of its time is left.
DUE_SOON_SHARE = 0.25


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("TICKETFLOW_SECRET") or secrets.token_hex(32),
        DATABASE=os.environ.get("TICKETFLOW_DB", str(DEFAULT_DATABASE)),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    @app.teardown_appcontext
    def close_db(_error=None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    with app.app_context():
        init_db()

    @app.before_request
    def check_csrf_token():
        if request.method != "POST" or app.config.get("SKIP_CSRF"):
            return
        expected = session.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected, request.form.get("csrf_token", "")):
            abort(400, "This form has expired. Go back, reload the page and try again.")

    def csrf_token() -> str:
        return session.setdefault("csrf_token", secrets.token_hex(16))

    @app.context_processor
    def inject_form_options():
        return {"statuses": STATUSES, "priorities": PRIORITIES, "categories": CATEGORIES,
                "sla_hours": SLA_HOURS, "csrf_token": csrf_token}

    @app.template_filter("pretty_date")
    def pretty_date(value: str) -> str:
        try:
            parsed = datetime.fromisoformat(value)
            return parsed.strftime("%d %b %Y, %H:%M")
        except (TypeError, ValueError):
            return value

    @app.route("/")
    def index():
        filters = {
            "q": request.args.get("q", "").strip(),
            "status": request.args.get("status", "").strip(),
            "priority": request.args.get("priority", "").strip(),
            "sla": request.args.get("sla", "").strip(),
        }
        tickets = find_tickets(filters)
        stats = get_dashboard_stats()
        return render_template("index.html", tickets=tickets, filters=filters, stats=stats)

    @app.route("/tickets/new", methods=("GET", "POST"))
    def new_ticket():
        if request.method == "GET":
            return render_template("new_ticket.html")

        form = {field: request.form.get(field, "").strip() for field in (
            "requester", "category", "priority", "subject", "description", "impact"
        )}
        errors = validate_ticket_form(form)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("new_ticket.html", form=form), 400

        now = utc_now()
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO tickets
                (ticket_number, requester, category, priority, subject, description, impact, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (next_ticket_number(), form["requester"], form["category"], form["priority"],
             form["subject"], form["description"], form["impact"], now, now),
        )
        db.commit()
        flash("Ticket created and added to the queue.", "success")
        return redirect(url_for("ticket_detail", ticket_id=cursor.lastrowid))

    @app.route("/tickets/<int:ticket_id>")
    def ticket_detail(ticket_id: int):
        ticket = get_ticket(ticket_id)
        if ticket is None:
            abort(404)
        notes = get_db().execute(
            "SELECT * FROM notes WHERE ticket_id = ? ORDER BY created_at DESC, id DESC",
            (ticket_id,),
        ).fetchall()
        return render_template("ticket_detail.html", ticket=ticket, notes=notes)

    @app.post("/tickets/<int:ticket_id>/status")
    def update_status(ticket_id: int):
        ticket = get_ticket(ticket_id)
        if ticket is None:
            abort(404)
        status = request.form.get("status", "").strip()
        if status not in STATUSES:
            flash("That status is not available.", "error")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))

        now = utc_now()
        resolved_at = now if status == "Resolved" else None
        get_db().execute(
            "UPDATE tickets SET status = ?, updated_at = ?, resolved_at = ? WHERE id = ?",
            (status, now, resolved_at, ticket_id),
        )
        get_db().commit()
        flash(f"Ticket moved to {status}.", "success")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    @app.post("/tickets/<int:ticket_id>/notes")
    def add_note(ticket_id: int):
        if get_ticket(ticket_id) is None:
            abort(404)
        author = request.form.get("author", "").strip() or "Support team"
        body = request.form.get("body", "").strip()
        if not body:
            flash("Add a note before saving.", "error")
        else:
            now = utc_now()
            db = get_db()
            db.execute(
                "INSERT INTO notes (ticket_id, author, body, created_at) VALUES (?, ?, ?, ?)",
                (ticket_id, author, body, now),
            )
            db.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now, ticket_id))
            db.commit()
            flash("Note added to the ticket.", "success")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    @app.get("/api/tickets")
    def api_tickets():
        filters = {
            "q": request.args.get("q", "").strip(),
            "status": request.args.get("status", "").strip(),
            "priority": request.args.get("priority", "").strip(),
            "sla": request.args.get("sla", "").strip(),
        }
        tickets = find_tickets(filters)
        return jsonify({"count": len(tickets), "tickets": tickets})

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "ticketflow"})

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def init_db() -> None:
    schema = (BASE_DIR / "schema.sql").read_text(encoding="utf-8")
    db = get_db()
    table = db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'tickets'"
    ).fetchone()
    if table is None:
        db.executescript(schema)
        db.commit()


def next_ticket_number() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    count = get_db().execute("SELECT COUNT(*) FROM tickets").fetchone()[0] + 1
    return f"TKT-{date_part}-{count:04d}"


def validate_ticket_form(form: dict[str, str]) -> list[str]:
    errors = []
    if not form["requester"]:
        errors.append("Requester name is required.")
    if form["category"] not in CATEGORIES:
        errors.append("Choose a valid ticket category.")
    if form["priority"] not in PRIORITIES:
        errors.append("Choose a valid priority.")
    if not form["subject"]:
        errors.append("A short subject is required.")
    if not form["description"]:
        errors.append("Describe the issue so another person can reproduce it.")
    if not form["impact"]:
        errors.append("Add the impact of the issue.")
    return errors


def format_duration(delta: timedelta) -> str:
    minutes = int(abs(delta).total_seconds() // 60)
    days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def with_sla(ticket: sqlite3.Row, now: datetime | None = None) -> dict:
    """Add the due time and SLA state, worked out from the priority and logged time."""
    result = dict(ticket)
    allowed = timedelta(hours=SLA_HOURS[ticket["priority"]])
    due = datetime.fromisoformat(ticket["created_at"]) + allowed
    result["due_at"] = due.isoformat()
    if ticket["resolved_at"]:
        met = datetime.fromisoformat(ticket["resolved_at"]) <= due
        result["sla_state"], result["sla_label"] = ("met", "Met") if met else ("missed", "Missed")
        return result
    left = due - (now or datetime.now(timezone.utc))
    if left < timedelta(0):
        result["sla_state"], result["sla_label"] = "overdue", f"{format_duration(left)} overdue"
    else:
        result["sla_state"] = "due-soon" if left < allowed * DUE_SOON_SHARE else "on-track"
        result["sla_label"] = f"{format_duration(left)} left"
    return result


def find_tickets(filters: dict[str, str]) -> list[dict]:
    query = "SELECT * FROM tickets WHERE 1 = 1"
    params: list[str] = []
    if filters.get("q"):
        query += " AND (ticket_number LIKE ? OR requester LIKE ? OR subject LIKE ? OR description LIKE ?)"
        search = f"%{filters['q']}%"
        params.extend([search, search, search, search])
    if filters.get("status") in STATUSES:
        query += " AND status = ?"
        params.append(filters["status"])
    if filters.get("priority") in PRIORITIES:
        query += " AND priority = ?"
        params.append(filters["priority"])
    query += " ORDER BY CASE priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, updated_at DESC"
    tickets = [with_sla(row) for row in get_db().execute(query, params)]
    if filters.get("sla") == "overdue":
        tickets = [ticket for ticket in tickets if ticket["sla_state"] == "overdue"]
    return tickets


def get_ticket(ticket_id: int) -> dict | None:
    row = get_db().execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return with_sla(row) if row else None


def get_dashboard_stats() -> dict[str, int | float | None]:
    db = get_db()
    totals = db.execute(
        "SELECT COUNT(*) AS total, SUM(status != 'Resolved') AS active, SUM(priority = 'Critical' AND status != 'Resolved') AS critical FROM tickets"
    ).fetchone()
    resolved = db.execute(
        "SELECT AVG((julianday(resolved_at) - julianday(created_at)) * 24) FROM tickets WHERE resolved_at IS NOT NULL"
    ).fetchone()[0]
    return {
        "total": totals["total"] or 0,
        "active": totals["active"] or 0,
        "critical": totals["critical"] or 0,
        "overdue": len(find_tickets({"sla": "overdue"})),
        "average_resolution_hours": round(resolved, 1) if resolved is not None else None,
    }


app = create_app()


if __name__ == "__main__":
    app.run()
