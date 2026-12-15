"""Everything a handler needs, passed around as `ctx`."""


class Context:
    def __init__(self, data_dir, config, store, clock, sender, templates_dir):
        self.data_dir = data_dir
        self.config = config
        self.store = store
        self.clock = clock
        self.sender = sender
        self.templates_dir = templates_dir

    @property
    def state(self):
        return self.store.state  # looked up each time: a rollback replaces the dict

    @property
    def lock(self):
        return self.store.lock

    def now(self):
        return self.clock.now()
