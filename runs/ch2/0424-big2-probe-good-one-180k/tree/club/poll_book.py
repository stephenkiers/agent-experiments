"""What the polls hold: counting answers, and what happens to them when people merge or are forgotten."""

from __future__ import annotations

from .records import ClubRecord, Member


def counts(record: ClubRecord, poll: dict, option: dict) -> dict:
    option_id = str(option["id"])
    found = {"yes": 0, "maybe": 0, "no": 0}
    for member_id, answers in poll["answers"].items():
        member = record.member(int(member_id))
        if member is None or not member.active:
            continue
        answer = answers.get(option_id)
        if answer in found:
            found[answer] += 1
    return found


def yes_from(record: ClubRecord, poll: dict, option: dict) -> list[Member]:
    people = []
    for member_id in poll["yes_order"].get(str(option["id"]), []):
        member = record.member(member_id)
        if member is not None and member.active:
            people.append(member)
    return people


def merge_into(record: ClubRecord, old: int, new: int) -> None:
    """The member who stays has the say: their answer counts before the double's."""
    for poll in record.polls.values():
        theirs = poll["answers"].pop(str(old), None)
        if theirs:
            mine = poll["answers"].setdefault(str(new), {})
            for option_id, answer in theirs.items():
                if mine.get(option_id) is None and answer is not None:
                    mine[option_id] = answer
                    order = poll["yes_order"].setdefault(option_id, [])
                    if answer == "yes" and old in order:
                        order[order.index(old)] = new
        for option_id, order in poll["yes_order"].items():
            if old in order:
                order.remove(old)
            seen = []
            for member_id in order:
                if member_id not in seen:
                    seen.append(member_id)
            poll["yes_order"][option_id] = seen


def forget_member(record: ClubRecord, member_id: int) -> None:
    for poll in record.polls.values():
        poll["answers"].pop(str(member_id), None)
        for order in poll["yes_order"].values():
            if member_id in order:
                order.remove(member_id)
