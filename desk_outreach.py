"""Private outreach queue and overview for Regional coverage."""

from collections import Counter
from datetime import datetime, timezone
from secrets import token_urlsafe
from time import time
from urllib.parse import urlsplit

from flask import abort, flash, redirect, render_template, request, url_for

from amateur_events import PACIFIC
from desk_records import (OUTREACH_STAGES, coverage_records, event_records, interview_status,
                          outreach_rows, preload_cards)
from nationwide_store import OUTREACH_FOLLOW_UP_SECONDS, STATES
from outreach_submissions import CONTACT_TYPES, contact_submission


def lineup_request_status(last_sent, received, now):
    if received:
        return 'Reply recorded'
    if last_sent:
        return 'Follow-up due' if now - last_sent >= OUTREACH_FOLLOW_UP_SECONDS else 'Request sent'
    return 'Request lineup'


def lineup_message(title, day, public_url, follow_up=False):
    opener = 'I’m following up from Hotdog Fighting.' if follow_up else 'I’m reaching out from Hotdog Fighting.'
    return (f"Hi, {opener} We’re putting together coverage for {title} on {day}. "
            "Could you send the latest confirmed bout lineup or a link to the official card? "
            "If any matchups are still pending, please flag those so we can leave them out for now.\n\n"
            f"Here’s our event page: {public_url}\n\nThanks,\nHotdog Fighting")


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

    @app.route('/interview-desk/lineup-request/<slug>', methods=['GET', 'POST'])
    def desk_lineup_request(slug):
        if not owner_signed_in():
            if request.method == 'POST':
                abort(403)
            return redirect(url_for('interview_login', next='assignments'))
        store = outreach_store()
        entry = store.card(slug) if store else None
        if not entry:
            abort(404)
        _, card = entry
        now = int(time())
        today = datetime.fromtimestamp(now, PACIFIC).date().isoformat()
        active = (card.get('calendar_visible', True) and card.get('end_date', card['date']) >= today
                  and not card.get('duplicate_of'))
        last_sent, received, note, lineup_url = store.lineup_request(slug) or (None, None, '', '')
        stage = lineup_request_status(last_sent, received, now)
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'save_contact' and active:
                try:
                    contact = contact_submission(request.form)
                except ValueError as exc:
                    flash(str(exc))
                else:
                    revision = store.save_outreach_submission(
                        slug, contact['kind'], token_urlsafe(18), card['date'], contact)
                    if contact['kind'] == 'promoter' and contact['email']:
                        if store.approve_promoter_contact(slug, revision, today):
                            flash('Promoter email saved for outreach.')
                        else:
                            flash('Contact saved for review. The existing outreach record may already have activity.')
                    else:
                        flash('Contact saved privately.')
            elif action == 'approve_contact' and active:
                if store.approve_promoter_contact(slug, request.form.get('revision', ''), today):
                    flash('Promoter contact approved.')
                else:
                    flash('Contact was not approved. Check the current card, submission and outreach status.')
            elif action == 'sent' and active:
                saved = store.mark_lineup_request_sent(slug, now)
                flash('Lineup request marked sent.' if saved else 'This request already has a recent send or reply.')
            elif action == 'reply' and (active or last_sent or received):
                note = request.form.get('note', '').strip()
                lineup_url = request.form.get('lineup_url', '').strip()
                try:
                    parsed = urlsplit(lineup_url)
                    valid_link = (lineup_url.lower().startswith('https://') and parsed.hostname
                                  and not parsed.username and not parsed.password
                                  and not any(ord(c) <= 32 or c.isspace() or c == '\\' for c in lineup_url))
                except ValueError:
                    valid_link = False
                if (not note and not lineup_url) or len(note) > 3000 or len(lineup_url) > 1000 or (lineup_url and not valid_link):
                    abort(400, 'Enter reply notes or an HTTPS lineup link. Notes can be up to 3,000 characters.')
                store.record_lineup_reply(slug, now, note, lineup_url)
                flash('Promoter reply saved privately.')
            else:
                abort(400)
            return redirect(url_for('desk_lineup_request', slug=slug), code=303)
        contacts = outreach_rows(store, now, slug)
        email = contacts[0]['email'] if contacts else ''
        public_url = 'https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug)
        draft = lineup_message(card['name'], card['date'], public_url, bool(last_sent))
        if stage == 'Request lineup' and (reservation := store.lineup_draft(slug)):
            stage = 'Gmail draft ready' if reservation[0] else 'Draft pending'
        dot_prompt = (f"Find the official public promoter contact for {card['name']} on {card['date']} "
                      f"at {card['venue']} ({card['state'].upper()}). Start with {public_url}. "
                      "Return the verified business email or official contact form or social profile and the source URL. "
                      "If you find a current official bout lineup, include its link. Do not contact anyone.")
        return render_template('local_desk.html', view='lineup_request', card=card, event_slug=slug,
                               active=active, stage=stage, last_sent=last_sent, note=note,
                               lineup_url=lineup_url, email=email, draft=draft, dot_prompt=dot_prompt,
                               public_url=public_url, state_name=STATES[card['state']],
                               contact_types=CONTACT_TYPES, submissions=store.outreach_submissions(slug))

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
