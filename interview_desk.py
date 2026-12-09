"""Read-only view of a selected card for the local owner desk."""

from collections import Counter
from datetime import date, datetime, timezone

from flask import url_for

from amateur_events import PACIFIC
from interview_storage import reserved_fighter_spots
from regional_discussion import interview_thread_key
from regional_polls import matchup_for


def recorded_time(value):
    if not value:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value) if len(value) > 10 else date.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(PACIFIC)
    return value


def time_label(value):
    if not value:
        return ''
    label = f'{value:%b} {value.day}, {value.year}'
    if isinstance(value, datetime):
        label += ' · ' + value.strftime('%I:%M %p %Z').lstrip('0')
    return label


def card_dashboard(slug, event, fighters, interviews, briefs, articles, community, *, limit,
                   voice_configured, voice_minutes, brief_upload_enabled, article_key, numbers=None):
    rows = []
    activity = []
    stories = []
    event_url = url_for('amateur_event_page', slug=slug)
    story_urls = {'': event_url}
    pair_numbers = {pair: number for number, pair in (numbers.items() if numbers is not None else enumerate(fighters))}
    tally = Counter()
    archived = []

    def record(kind, title, detail, timestamp, href):
        stamp = recorded_time(timestamp)
        if stamp:
            day = stamp.date() if isinstance(stamp, datetime) else stamp
            activity.append(dict(kind=kind, title=title, detail=detail, day=day.isoformat(),
                                 at=stamp.isoformat(), when=time_label(stamp), href=href))

    for position, (fighter, opponent) in enumerate(fighters):
        number = pair_numbers[fighter, opponent]
        item = interviews.get((fighter, opponent))
        brief = briefs.get(fighter)
        has_brief = brief is not None and brief.opponent == opponent and bool(brief.text.strip())
        status = ('Invite revoked' if item.revoked_at else 'Invite expired' if item.expired else item.status) if item else 'No invite yet'
        confirmed = bool(matchup_for(fighter, opponent))
        if not confirmed and status in ('No invite yet', 'Invited', 'Invite expired', 'Invite revoked'):
            status = 'Awaiting confirmed matchup'
        rows.append(dict(number=number, fighter=fighter, opponent=opponent, confirmed=confirmed,
                         bout_number=event['lineup'][position // 2]['number'] if 'lineup' in event else position // 2 + 1,
                         weight=event['bouts'][position // 2][2],
                         title_bout=('club title' in event['lineup'][position // 2]['details'].casefold()
                                     if 'lineup' in event else
                                     {fighter, opponent} == set(event.get('club_title_bout', ()))),
                         item=item, status=status, eligible=confirmed and status in ('No invite yet', 'Invite expired', 'Invite revoked'),
                         brief=brief.text if has_brief else '', verified_on=brief.verified_on if has_brief else None,
                         consent_label=time_label(recorded_time(item.consented_at)) if item else '',
                         expires_label=time_label(recorded_time(item.expires)) if item else '',
                         invited_label=time_label(recorded_time(item.invited_at)) if item else '',
                         drafted_label=time_label(recorded_time(item.drafted_at)) if item else '',
                         published_label=time_label(recorded_time(item.published_at)) if item else ''))
        if has_brief:
            record('brief', 'Brief verified', fighter, brief.verified_on, f'#fighter-{number}')

    for item in interviews.values():
        if item.interview_kind == 'demo':
            continue
        number = pair_numbers.get((item.fighter, item.opponent))
        status = 'Invite revoked' if item.revoked_at else 'Invite expired' if item.expired else item.status
        if item.interview_kind == 'promoter':
            fighter_link = '#promoter-' + article_key(item)
        else:
            tally[status] += 1
            if number is None:
                archived.append(item)
            if item.interview_kind == 'coach':
                fighter_link = '#coach-' + article_key(item) if number is not None else '#previous-matchups'
            else:
                fighter_link = f'#fighter-{number}' if number is not None else None
        guest = f'{item.coach_name} · coach for {item.fighter}' if item.interview_kind == 'coach' else item.fighter
        record('invite', 'Invite created', guest, item.invited_at, fighter_link)
        if item.revoked_at:
            record('invite', 'Invite revoked', guest, item.revoked_at, fighter_link)
        elif item.expired:
            record('invite', 'Invite expired', guest, item.expires, fighter_link)
        record('consent', 'Interview consent given', guest, item.consented_at, fighter_link)
        review_link = (url_for('interview_review', slug=slug, number=number)
                       if item.interview_kind == 'fighter' and number is not None and status == 'Draft ready' else fighter_link)
        record('draft', 'Draft created', guest, item.drafted_at, review_link)
        if status == 'Published':
            href = url_for('preview_interview_article', slug=slug, key=article_key(item))
            stamp = recorded_time(item.published_at)
            day = stamp.date() if isinstance(stamp, datetime) else stamp
            stories.append(dict(title=item.title, kind=item.article_kind,
                                day=day.isoformat() if day else None, href=href))
            story_urls[interview_thread_key(item)] = href
            record('published', 'Interview published', item.title, stamp, href)

    for key, article in articles.items():
        href = url_for('amateur_story', slug=slug, story_slug=key)
        story_urls['story:' + key] = href
        day = article.get('published_on')
        stories.append(dict(title=article['title'], kind=article.get('type', 'Article'), day=day, href=href))
        record('article', 'Article published', article['title'], day, href)

    approved, pending, recent = community
    for comment in recent:
        thread_url = story_urls.get(comment.thread_key)
        record('comment', 'Comment posted', comment.thread_title or event['title'], comment.created_at,
               thread_url + '#discussion' if thread_url else url_for('event_comment_queue'))

    # Date-only entries belong after timed updates on their California day.
    activity.sort(key=lambda entry: (entry['day'], datetime.fromisoformat(entry['at']).timestamp()
                                    if 'T' in entry['at'] else 0), reverse=True)
    stories.sort(key=lambda entry: entry['day'] or '', reverse=True)
    reserved = reserved_fighter_spots(interviews)
    stats = dict(fighters=len(fighters), bouts=len(event['bouts']), briefs=sum(bool(row['brief']) for row in rows),
                 reserved=reserved, remaining=max(0, limit - reserved), limit=limit, invited=tally['Invited'],
                 in_progress=tally['In progress'], drafts=tally['Draft ready'], published=tally['Published'],
                 expired=tally['Invite expired'], articles=len(articles), comments=approved, pending_comments=pending)
    return dict(stats=stats, rows=rows, activity=activity, stories=stories, archived=archived, recent_comments=recent,
                voice_configured=voice_configured, voice_minutes=voice_minutes, brief_upload_enabled=brief_upload_enabled)
