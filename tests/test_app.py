import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import create_app, get_db, with_sla

VALID = {"requester": "Test User", "category": "Network", "priority": "Critical",
         "subject": "Office Wi-Fi is down", "description": "No device can connect.", "impact": "Everyone"}


class TicketFlowTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = create_app({"TESTING": True, "SKIP_CSRF": True,
                               "DATABASE": str(Path(self.folder.name) / "test.db")})
        self.client = self.app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def add(self, **changes):
        return self.client.post("/tickets/new", data=VALID | changes, follow_redirects=True)

    def age(self, hours, ticket_id=1):
        logged = datetime.now(timezone.utc) - timedelta(hours=hours)
        with self.app.app_context():
            get_db().execute("UPDATE tickets SET created_at = ? WHERE id = ?", (logged.isoformat(), ticket_id))
            get_db().commit()

    def test_every_page_loads(self):
        self.assertIn(b"queue is empty", self.client.get("/").data)
        self.add()
        for path in ("/", "/tickets/new", "/tickets/1"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.get("/tickets/99").status_code, 404)

    def test_invalid_ticket_is_rejected_and_keeps_what_was_typed(self):
        response = self.client.post("/tickets/new", data=VALID | {"impact": " "})
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Office Wi-Fi is down", response.data)
        self.assertEqual(self.client.get("/api/tickets").json["count"], 0)

    def test_critical_count_uses_priority_and_ignores_resolved(self):
        self.add()
        self.assertRegex(self.client.get("/").data.decode(), r"Critical</dt><dd>1<")
        self.client.post("/tickets/1/status", data={"status": "Resolved"})
        self.assertRegex(self.client.get("/").data.decode(), r"Critical</dt><dd>0<")

    def test_overdue_filter(self):
        self.add()
        self.add(priority="Low", subject="New mouse")
        self.age(5, 1)
        self.age(5, 2)
        overdue = self.client.get("/api/tickets?sla=overdue").json
        self.assertEqual([t["subject"] for t in overdue["tickets"]], ["Office Wi-Fi is down"])

    def test_sla_states(self):
        logged = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
        ticket = {"priority": "High", "created_at": logged.isoformat(), "resolved_at": None}
        for hours, state in ((1, "on-track"), (7, "due-soon"), (9, "overdue")):
            self.assertEqual(with_sla(ticket, logged + timedelta(hours=hours))["sla_state"], state)
        for hours, state in ((8, "met"), (9, "missed")):
            done = ticket | {"resolved_at": (logged + timedelta(hours=hours)).isoformat()}
            self.assertEqual(with_sla(done)["sla_state"], state)

    def test_notes_are_saved_and_escaped(self):
        self.add()
        page = self.client.post("/tickets/1/notes", data={"body": "<script>x</script>"}, follow_redirects=True).data
        self.assertIn(b"&lt;script&gt;x", page)

    def test_unknown_status_is_refused(self):
        self.add()
        self.client.post("/tickets/1/status", data={"status": "Deleted"})
        self.assertEqual(self.client.get("/api/tickets").json["tickets"][0]["status"], "Open")

    def test_forms_need_a_csrf_token(self):
        self.app.config["SKIP_CSRF"] = False
        self.assertEqual(self.client.post("/tickets/new", data=VALID).status_code, 400)
        token = re.search(r'name="csrf_token" value="(\w+)"', self.client.get("/tickets/new").data.decode())[1]
        self.assertEqual(self.client.post("/tickets/new", data=VALID | {"csrf_token": token}).status_code, 302)


if __name__ == "__main__":
    unittest.main()
