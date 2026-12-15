"""Organiser-only reads of the audit log and the failed-mail list."""


def read_log(ctx, actor, params, query, body):
    return 200, {"log": list(ctx.state["log"])}


def mail_failures(ctx, actor, params, query, body):
    return 200, {"failures": list(ctx.state["failures"])}
