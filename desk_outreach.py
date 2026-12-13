"""Private outreach queue and overview for Regional coverage."""

from collections import Counter
from datetime import datetime, timezone
from time import time

from flask import abort, flash, redirect, render_template, request, url_for

from amateur_events import PACIFIC
from desk_records import (OUTREACH_STAGES, coverage_records, event_records, interview_status,
                          outreach_rows, preload_cards)
from nationwide_store import STATES


def register_outreach_desk(app, owner_signed_in, get_cards, get_interviews):
    def outreach_store():
        return app.extensions.get('nationwide')

    def counts(rows):
        return Counter(row['stage'] for row in rows)

    def snapshot():
        return outreach_rows(outreach_store(), int(time()))

    @app.get('/interview-desk/outreach')
    def desk_outreach():
        filters = {key: request.args[key] for key in ('q', 'state', 'stage', 'page') if key in request.args}
        return redirect(url_for('desk_events', **filters))

    @app.route('/interview-desk/outreach/<slug>', methods=['GET', 'POST'])
    def desk_outreach_contact(slug):
        if not owner_signed_in():
            if request.method == 'POST':
                abort(403)
            return redirect(url_for('interview_login', next='outreach'))
        store = outreach_store()
        now = int(time())
        rows = outreach_rows(store, now, slug)
        if not rows:
            abort(404)
        contact = rows[0]
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'claim':
                saved = store.claim_outreach(slug, now)
            elif action == 'sent':
                saved = contact['stage'] == 'Claimed' and store.mark_sent(slug, now)
            elif action == 'followup':
                saved = contact['stage'] == 'Follow-up due' and store.mark_followed_up(slug, now)
            elif action == 'reply':
                saved = store.mark_replied(slug, now, request.form.get('note', '').strip()[:3000])
            else:
                abort(400)
            flash('Outreach updated.' if saved else 'The record changed. Check the current status before continuing.')
            return redirect(url_for('desk_outreach_contact', slug=slug), code=303)
        public_url = 'https://hotdogfighting.com' + url_for(
            'amateur_event_page', slug=slug, utm_source='email', utm_medium='email',
            utm_campaign='regional_outreach', utm_content='promoter')
        if contact['sent']:
            message = f"Hi, I'm following up on our Hotdog Fighting listing for {contact['title']}. Here's the card if you'd like to share it with fighters and fans:"
        else:
            message = f"Hi, we’ve listed {contact['title']} on Hotdog Fighting. Here’s the public card if you’d like to share it with fighters and fans:"
        draft = f"Subject: {contact['title']} on Hotdog Fighting\n\n{message}\n\n{public_url}\n\nIf the lineup or event details have changed, reply here and we’ll take a look.\n\nThanks,\nHotdog Fighting"
        return render_template('local_desk.html', view='contact', contact=contact, draft=draft,
                               public_url=public_url, names=STATES)

    def overview():
        rows = snapshot()
        totals = counts(rows)
        preload_cards(outreach_store())
        events = list(event_records(app, get_cards()))
        upcoming = [row for row in events if row['status'] == 'Upcoming']
        coverage = list(coverage_records(app))
        now = datetime.now(timezone.utc)
        interviews = Counter(interview_status(kind, status, expires, revoked, now)
                             for _, _, kind, status, _, expires, revoked, _ in get_interviews())
        state_events = Counter(row['state'] for row in upcoming)
        state_contacts = Counter(state for state, _ in {(row['state'], row['email'].casefold()) for row in rows})
        state_followups = Counter(row['state'] for row in rows if row['stage'] == 'Follow-up due')
        return render_template('local_desk.html', view='workspace', totals=totals,
                               events=len(events), upcoming=len(upcoming), states=len(state_events),
                               contacts=len({row['email'].casefold() for row in rows}), coverage=len(coverage),
                               interviews=interviews,
                               outreach_enabled=bool(outreach_store()), names=STATES,
                               state_rows=[(state, count, state_contacts[state], state_followups[state])
                                           for state, count in state_events.most_common()],
                               priorities=[row for row in rows if row['stage'] in OUTREACH_STAGES[:3]][:6])

    return overview
