"""The walking club's trip sign-up service: members, trips, places, waiting lists and mail.

Modules, in the order they depend on each other:
  errors   - exceptions shared by everything
  clock    - ISO 8601 times and the club clock (DATA_DIR/now.txt)
  config   - environment settings and DATA_DIR/config.json
  storage  - saving the state file, and the export and import documents
  mail     - mail templates and senders
  rules    - places, queues, offers, reminders and alerts (no I/O)
  service  - the operations, who may call them, and the mail they cause
  web      - HTTP routes and JSON
  app      - start-up checks and the running server
"""
