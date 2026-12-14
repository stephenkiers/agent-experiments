"""What a single unit of work needs: the database, the settings and the time."""


class Context:
    def __init__(self, db, config, now):
        self.db = db
        self.config = config
        self.now = now

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, actor_id, action, member_id=None, trip_id=None):
        """Add to the history that organisers can read."""
        self.run("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                 self.now, actor_id, action, member_id, trip_id)
