"""Walking club trip service: sign-ups, waiting lists, reminders and email.

Module map:
    settings.py   environment variables and DATA_DIR/config.json
    clock.py      the current time (honours DATA_DIR/now.txt) and time formatting
    store.py      the saved state (DATA_DIR/state.json), written atomically
    templates.py  email wording from templates/<kind>.txt
    mail.py       the mail queue, retries and the pluggable sender
    service.py    the club's rules: members, trips, places and waiting lists
    transfer.py   GET /export and IMPORT_FILE
    api.py        the JSON-over-HTTP layer
"""
