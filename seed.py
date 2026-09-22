from app import create_app, get_db, utc_now


DEMO_TICKETS = [
    {
        "ticket_number": "TKT-DEMO-0001",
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
        now = utc_now()
        for ticket in DEMO_TICKETS:
            resolved_at = now if ticket["status"] == "Resolved" else None
            db.execute(
                """
                INSERT INTO tickets
                    (ticket_number, requester, category, priority, status, subject, description, impact, created_at, updated_at, resolved_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ticket["ticket_number"], ticket["requester"], ticket["category"], ticket["priority"],
                 ticket["status"], ticket["subject"], ticket["description"], ticket["impact"], now, now, resolved_at),
            )
        db.commit()
    print("Loaded 3 demo tickets into data/ticketflow.db")


if __name__ == "__main__":
    main()
