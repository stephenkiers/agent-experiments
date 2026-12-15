"""Everything that happens because time passes: reminders, the late-window offer, the
empty-place alert and mail retries. `tick` is idempotent; it runs twice a second and also
after every change, so nothing waits for the next request."""
import logging
import threading

from . import auth, mail, trips

log = logging.getLogger("club.scheduler")
INTERVAL_SECONDS = 0.5  # the contract allows 2


def tick(ctx):
    with ctx.lock:
        try:
            for trip in list(ctx.state["trips"].values()):
                trips.rebalance(ctx, trip)
                trips.send_reminders(ctx, trip)
            auth.prune(ctx)
            ctx.store.commit()
            mail.deliver_due(ctx)
        except Exception:
            log.exception("scheduled work failed")
            ctx.store.rollback()


def start(ctx):
    stop = threading.Event()

    def loop():
        while not stop.wait(INTERVAL_SECONDS):
            tick(ctx)

    thread = threading.Thread(target=loop, name="scheduler", daemon=True)
    thread.start()
    return stop
