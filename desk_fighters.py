"""Confirmed Regional fighters and the interview status for each matchup."""

from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, render_template, request, session, url_for

from amateur_events import PACIFIC
from desk_records import PAGE_SIZE, event_records, interview_status, preload_cards
from interview_desk import time_label
from nationwide_store import STATES
from regional_polls import matchup_for


WINDOWS = {7: 'Next 7 days', 30: 'Next 30 days', 90: 'Next 90 days'}
STAGES = {'available': 'Needs invite', 'invited': 'Invited',
          'progress': 'In progress', 'draft': 'Draft ready', 'published': 'Published'}
AVAILABLE = {'No invite yet', 'Invite expired', 'Invite revoked'}
CHANNELS = {'instagram': 'Instagram', 'email': 'Email', 'sms': 'Text message',
            'facebook': 'Facebook', 'tiktok': 'TikTok', 'other': 'Other'}
OUTREACH_STAGES = {'new': 'Not contacted', 'contacted': 'Contacted', 'follow-up': 'Follow-up needed',
                   'replied': 'Replied', 'declined': 'Declined'}
PROFILE_HOSTS = {'instagram': 'instagram.com', 'facebook': 'facebook.com', 'tiktok': 'tiktok.com'}


def outreach_destination(channel, value):
    if not value:
        return ''
    if channel == 'instagram' and re.fullmatch(r'@?[a-zA-Z0-9_.]{1,30}', value):
        return f'https://www.instagram.com/{value.lstrip("@")}/'
    if channel == 'email':
        if re.fullmatch(r'[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', value):
            return value
        return None
    if channel == 'sms':
        if not re.fullmatch(r'\+?[0-9(). -]+', value):
            return None
        number = re.sub(r'[^0-9+]', '', value)
        return number if 7 <= len(number.lstrip('+')) <= 15 else None
    try:
        address = urlsplit(value)
        host = address.hostname or ''
        port = address.port
    except ValueError:
        return None
    if (address.scheme != 'https' or address.username is not None or address.password is not None
            or port not in (None, 443) or '.' not in host or any(c.isspace() or ord(c) < 32 or c == '\\' for c in value)):
        return None
    if channel in PROFILE_HOSTS and host not in (PROFILE_HOSTS[channel], 'www.' + PROFILE_HOSTS[channel]):
        return None
    return value


def upcoming_fighter_cards(app, get_cards, *, state='', sport='', end=None):
    nationwide = app.extensions.get('nationwide')
    preload_cards(nationwide)
    if nationwide:
        g.nationwide_lineups = nationwide.lineups()
    catalog = dict.fromkeys([*get_cards(), *g.get('nationwide_cards', {})])
    return sorted((card for card in event_records(app, catalog, state=state, sport=sport)
                   if card['status'] == 'Upcoming' and (not end or card['date'] <= end)),
                  key=lambda card: (card['date'], card['title'].casefold(), card['slug']))


def register_fighters_desk(app, owner_signed_in, get_cards, get_roster, get_interviews, pair_guard,
                           outreach_store, get_event, active_invite, get_brief, get_briefs, brief_edit_url):
    @app.get('/interview-desk/fighters')
    def desk_fighters():
        if not owner_signed_in():
            return redirect(url_for('interview_login', next='fighters'))
        state = request.args.get('state', '').strip().casefold()
        sport = request.args.get('sport', '')
        stage = request.args.get('stage', '')
        outreach = request.args.get('outreach', '')
        brief_filter = request.args.get('brief', '')
        window = request.args.get('days', type=int)
        card_filter = request.args.get('card', '')
        query = request.args.get('q', '').strip()[:150]
        search = query.casefold()
        today = datetime.now(PACIFIC).date()
        end = (today + timedelta(days=window - 1)).isoformat() if window in WINDOWS else None

        cards = upcoming_fighter_cards(app, get_cards, state=state, sport=sport, end=end)
        if card_filter and all(card['slug'] != card_filter for card in cards):
            card_filter = ''
        briefs = get_briefs([card['slug'] for card in cards if not card_filter or card['slug'] == card_filter])
        now = datetime.now(timezone.utc)
        interview_states = {
            (slug, name, opponent): interview_status(kind, status, expires, revoked, now)
            for slug, name, kind, status, _, expires, revoked, opponent in get_interviews() if kind == 'fighter'
        }
        outreach_states = outreach_store().summaries()
        rows = []
        available = 0
        loaded_briefs = 0
        card_choices = []
        for card in cards:
            slug = card['slug']
            pairs = [pair for pair in dict.fromkeys(get_roster(slug)) if matchup_for(*pair)]
            if not pairs:
                continue
            card_choices.append(card)
            if card_filter and slug != card_filter:
                continue
            for name, opponent in pairs:
                matchup = pair_guard(name, opponent)
                status = interview_states.get((slug, name, opponent), 'No invite yet')
                status = {'Revoked': 'Invite revoked', 'Expired': 'Invite expired'}.get(status, status)
                can_invite = status in AVAILABLE
                searchable = ' '.join((name, opponent, card['title'], card['context'],
                                       STATES.get(card['state'], ''))).casefold()
                if search not in searchable or (stage == 'available' and not can_invite):
                    continue
                if stage in STAGES and stage != 'available' and status != STAGES[stage]:
                    continue
                progress, has_reply = outreach_states.get((slug, matchup), ('new', False))
                if (outreach in OUTREACH_STAGES and progress != outreach) or (outreach == 'written' and not has_reply):
                    continue
                brief = briefs.get((slug, name, opponent))
                if (brief_filter == 'loaded' and not brief) or (brief_filter == 'missing' and brief):
                    continue
                available += can_invite
                loaded_briefs += bool(brief)
                rows.append(dict(card, name=name, opponent=opponent, invite_status=status,
                                 outreach_status=OUTREACH_STAGES[progress],
                                 brief=brief,
                                 written_reply=has_reply,
                                 outreach_url=url_for('desk_fighter_outreach', slug=slug, matchup=matchup),
                                 roster_url=url_for('desk_event_workspace', event_slug=slug,
                                                    matchup=matchup, _anchor='fighters')))
        page = min(max(1, request.args.get('page', 1, type=int)), max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE))
        start = (page - 1) * PAGE_SIZE
        return render_template('local_desk.html', view='fighters', rows=rows[start:start + PAGE_SIZE],
                               total=len(rows), cards_count=len({row['slug'] for row in rows}), available=available,
                               loaded_briefs=loaded_briefs, brief_filter=brief_filter,
                               names=STATES, windows=WINDOWS, stages=STAGES, card_choices=card_choices,
                               outreach=outreach, outreach_stages=OUTREACH_STAGES,
                               state=state, sport=sport, stage=stage, days=window, card=card_filter, q=query,
                               page=page, has_next=start + PAGE_SIZE < len(rows))

    @app.route('/interview-desk/fighters/<slug>/<matchup>', methods=['GET', 'POST'])
    def desk_fighter_outreach(slug, matchup):
        if not owner_signed_in():
            if request.method == 'POST':
                abort(403)
            return redirect(url_for('interview_login', next='fighters'))
        event = get_event(slug)
        pair = next((pair for pair in get_roster(slug, event)
                     if matchup_for(*pair) and pair_guard(*pair) == matchup), None)
        if not pair:
            abort(404)
        store = outreach_store()
        record = store.get(slug, matchup)
        error = ''
        status = 200
        if request.method == 'POST':
            channel = request.form.get('channel', '')
            submitted_stage = request.form.get('stage', '')
            raw_destination = request.form.get('destination', '').strip()
            notes = request.form.get('notes', '').strip()
            questions = request.form.get('questions', '')
            answers = request.form.get('answers', '')
            if not answers.strip():
                answers = ''
            revision = request.form.get('revision', type=int)
            destination = outreach_destination(channel, raw_destination)
            if channel not in CHANNELS or submitted_stage not in OUTREACH_STAGES or revision is None or revision < 0:
                abort(400)
            submitted = dict(channel=channel, destination=destination or '', stage=submitted_stage,
                             notes=notes, questions=questions, answers=answers)
            too_long = len(raw_destination) > 400 or len(notes) > 2000 or len(questions) > 3000 or len(answers) > 8000
            if destination is None or too_long or any('\x00' in value for value in submitted.values()):
                error = 'Check the contact format and the character limits on the outreach fields.'
                record.update(submitted, destination=raw_destination, revision=revision)
                status = 400
            elif not store.save(slug, matchup, submitted,
                                session.get('desk_staff', 'Owner'), datetime.now(PACIFIC).isoformat(), revision):
                error = 'Someone updated this record while you had it open. Your unsaved text is below. Open the latest version to compare before saving.'
                record.update(submitted, revision=revision)
                status = 409
            else:
                flash('Fighter outreach updated.')
                return redirect(url_for('desk_fighter_outreach', slug=slug, matchup=matchup), code=303)
        fighter, opponent = pair
        invite = active_invite(slug, pair)
        brief = get_brief(slug, pair)
        public_url = 'https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug)
        message = (f'Hey {fighter.split()[0]}, this is the Hotdog Fighting team. '
                   f'Would you be up for a quick interview about your matchup with {opponent} at {event["title"]}?\n\n'
                   f'Here’s the event page: {public_url}')
        if invite and not app.config.get('INTERVIEW_PREVIEW'):
            message += f'\n\nHere’s your private interview link if you’re in: {invite}'
        else:
            message += '\n\nIf you’re interested, reply and we’ll send you a private interview link.'
        address = outreach_destination(record['channel'], record['destination'])
        scheme = {'email': 'mailto', 'sms': 'sms'}.get(record['channel'])
        profile_url = f'{scheme}:{address}' if address and scheme else address
        starter_questions = (f'Hey {fighter.split()[0]}, we’re covering {event["title"]} at Hotdog Fighting. '
                             f'Would you answer a few questions for our coverage?\n\n'
                             '1. What has been the focus of your camp for this matchup?\n'
                             f'2. What do you expect to learn about yourself against {opponent}?\n'
                             '3. What do you want fans to know about you before the fight?\n\n'
                             'Reply here when you have a chance and let us know if we can quote your answers.')
        return render_template('local_desk.html', view='fighter_outreach', fighter=fighter, opponent=opponent,
                               event=event, record=record, channels=CHANNELS, outreach_stages=OUTREACH_STAGES,
                               profile_url=profile_url, message=message, invite=invite, error=error,
                               starter_questions=starter_questions, conflict=status == 409, brief=brief,
                               brief_edit_url=brief_edit_url(slug, pair),
                               saved_at=time_label(datetime.fromisoformat(record['updated'])) if record['updated'] else '',
                               roster_url=url_for('desk_event_workspace', event_slug=slug, matchup=matchup,
                                                  _anchor='fighters')), status
