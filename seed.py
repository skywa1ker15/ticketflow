from datetime import datetime, timedelta, timezone

from app import create_app, get_db


DEMO_TICKETS = [
    {
        "ticket_number": "TKT-DEMO-0001",
        "logged_hours_ago": 7,
        "requester": "Maya Patel",
        "category": "Access",
        "priority": "High",
        "status": "Open",
        "subject": "Cannot access the finance shared drive",
        "description": "The finance share returns an access denied message after the user's password was reset.",
        "impact": "Maya cannot complete the monthly supplier reconciliation.",
    },
    {
        "ticket_number": "TKT-DEMO-0002",
        "logged_hours_ago": 6,
        "requester": "Daniel Smith",
        "category": "Hardware",
        "priority": "Critical",
        "status": "In Progress",
        "subject": "Laptop will not power on",
        "description": "The laptop shows no lights or fan noise, even when connected to the dock and charger.",
        "impact": "User is unable to work remotely and has a customer call this afternoon.",
    },
    {
        "ticket_number": "TKT-DEMO-0003",
        "logged_hours_ago": 30,
        "resolved_hours_ago": 26,
        "requester": "Aisha Khan",
        "category": "Software",
        "priority": "Medium",
        "status": "Resolved",
        "subject": "VPN client gets stuck at 80 percent",
        "description": "The VPN connection stalled after a client update. Reinstalling the network profile fixed it.",
        "impact": "Remote access was unavailable for approximately 30 minutes.",
    },
]


def main() -> None:
    app = create_app()
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM notes")
        db.execute("DELETE FROM tickets")
        now = datetime.now(timezone.utc).replace(microsecond=0)
        for ticket in DEMO_TICKETS:
            created_at = (now - timedelta(hours=ticket["logged_hours_ago"])).isoformat()
            resolved_at = None
            if "resolved_hours_ago" in ticket:
                resolved_at = (now - timedelta(hours=ticket["resolved_hours_ago"])).isoformat()
            db.execute(
                """
                INSERT INTO tickets
                    (ticket_number, requester, category, priority, status, subject, description, impact, created_at, updated_at, resolved_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ticket["ticket_number"], ticket["requester"], ticket["category"], ticket["priority"],
                 ticket["status"], ticket["subject"], ticket["description"], ticket["impact"],
                 created_at, resolved_at or created_at, resolved_at),
            )
        db.commit()
    print("Loaded 3 demo tickets into data/ticketflow.db")


if __name__ == "__main__":
    main()
