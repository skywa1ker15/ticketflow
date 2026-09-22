# Contributing to TicketFlow

Thanks for taking a look. TicketFlow is intentionally small, so changes should keep the main support workflow easy to understand.

## Local workflow

1. Create a virtual environment and install `requirements.txt`.
2. Run `python -m unittest discover -s tests -v` before opening a pull request.
3. If you change a user-facing flow, include a short note in the pull request and update the README if the setup or API changes.

## Code style

- Keep business rules in Python rather than duplicating them in templates.
- Use parameterised SQL queries.
- Prefer small, readable functions over clever abstractions.
- Add a test for a new validation rule or ticket lifecycle behaviour.
