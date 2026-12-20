"""The standard wording of every email.

The secretary edits the copies in templates/, not this file. These are used only when a template
there is missing or broken.
"""

STANDARD = {
    'login': ('Your login link for the walking club',
        "Hello $name,\n\nUse this link to log in:\n\n$link\n\nIt works for a few days, and you can use it more than once. If you didn't ask for it, you can ignore this email."),
    'welcome': ('Welcome to the walking club trips',
        "Hello $name,\n\nYou've been added to the club's trip sign-up. To get in, ask for a login link with this email address."),
    'going': ("You're going: $trip_title",
        'Hello $name,\n\nYou have a place on $trip_title, $starts_at.\nMeeting point: $meeting_point'),
    'waiting': ('Waiting list: $trip_title',
        "Hello $name,\n\n$trip_title ($starts_at) is full. You're number $position on the waiting list.\n\nIf a place comes up we'll email you."),
    'guest_added': ('Guest added: $trip_title',
        'Hello $name,\n\nYour guest has been added to your booking for $trip_title, $starts_at. You and your guest go together.'),
    'guest_removed': ('Guest removed: $trip_title',
        'Hello $name,\n\nYour guest has been removed from your booking for $trip_title, $starts_at. Your own booking is unchanged.'),
    'dropped_out': ("You've dropped out: $trip_title",
        "Hello $name,\n\nYou're no longer signed up for $trip_title, $starts_at."),
    'promoted': ("You've got a place: $trip_title",
        "Hello $name,\n\nA place came free and it's yours: you're going on $trip_title, $starts_at.\nMeeting point: $meeting_point\n\nIf you can't go, please sign in and drop out, or reply to this email."),
    'place_offered': ('A place is free: $trip_title',
        "Hello $name,\n\nThere is a free place on $trip_title, $starts_at. The first person to accept gets it: sign in and choose Accept on this trip.\n\nIf you have a guest you need two free places (or remove your guest first). You don't have a place until you accept."),
    'place_taken': ('The place has gone: $trip_title',
        "Hello $name,\n\nThe free place on $trip_title, $starts_at, has been taken. Please don't turn up expecting to go. You're still on the waiting list."),
    'reminder': ('Reminder: $trip_title',
        "Hello $name,\n\nYou're going on $trip_title, $starts_at.\nMeeting point: $meeting_point\n\nIf you can't go, please drop out so someone else can have your place: sign in and choose Drop out on this trip, or reply to this email."),
    'time_changed': ('New time: $trip_title',
        "Hello $name,\n\n$trip_title has moved.\nWas: $old_starts_at\nNow: $starts_at\n\nYour place, or your spot on the waiting list, is kept. If the new time doesn't suit you, please drop out."),
    'cancelled': ('Cancelled: $trip_title',
        'Hello $name,\n\n$trip_title, $starts_at, has been cancelled.\nReason: $reason'),
    'reopened': ('Back on: $trip_title',
        "Hello $name,\n\n$trip_title, $starts_at, is back on. It had been cancelled.\nMeeting point: $meeting_point\n\nYour place, or your spot on the waiting list, is as it was. If you can't make it, please sign in and drop out."),
    'contact_news': ('Trip news: $trip_title',
        "Hello $name,\n\n$news\n\nTrip: $trip_title, $starts_at.\nYou're a contact for this trip: you may want to phone anyone who doesn't see email."),
    'empty_place': ('Still a free place: $trip_title',
        'Hello $name,\n\n$trip_title, $starts_at, still has a free place that was offered to the waiting list and not taken. You may want to phone someone.'),
}
