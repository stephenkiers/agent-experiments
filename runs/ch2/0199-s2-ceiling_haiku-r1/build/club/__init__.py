"""Back end for a walking club's trip sign-ups: members, trips, waiting lists and mail.

Modules:
    errors   the refusal exception the HTTP layer turns into a 4xx reply
    clock    the server's notion of "now" (DATA_DIR/now.txt, else the real time)
    config   the club's settings (DATA_DIR/config.json)
    store    saving the state to DATA_DIR/state.json
    mail     templates, and sending mail to the outbox or a MAIL_SENDER module
    service  the rules: logins, members, trips, places, offers, reminders
    app      start-up: reads the environment and builds the service
    web      the HTTP layer: routes, JSON, and refusals
"""
