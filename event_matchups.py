"""Public, event-scoped matchup links and published coverage for both event feeds."""

from collections import Counter
import re
import sqlite3
from unicodedata import normalize

import psycopg
from flask import current_app, request, url_for

from regional_polls import matchup_for


_LIMIT = re.compile(r'(?<![\w.])(\d{2,3}(?:\.\d+)?)[\s-]*(lbs?|pounds?|kgs?)\b', re.I)
_CLASS = re.compile(r'\b(?:(?:super|junior|jr\.?|light|mini)[ -])?(?:atom|straw|minimum|fly|bantam|'
                    r'feather|light|welter|middle|cruiser|bridger|heavy|catch|iron|open)weight\b', re.I)


def lineup_weight(details):
    """Show a reported limit or class without inferring pounds from a division."""
    details = details or ''
    limits = list(_LIMIT.finditer(details))
    if len(limits) == 1:
        limit = limits[0]
        if not re.search(r'\d\s*(?:[-–—/]|to)\s*$', details[:limit.start()], re.I):
            unit = 'kg' if limit[2].lower().startswith('kg') else 'lb'
            return f'{limit[1]} {unit}'
    classes = _CLASS.findall(details)
    return classes[0].replace('-', ' ').title() if len(classes) == 1 else ''


def words(value):
    text = normalize('NFKD', value or '').casefold()
    return ' ' + ' '.join(re.findall(r'[^\W_]+', ''.join(c for c in text if not 0x300 <= ord(c) <= 0x36f))) + ' '


def card_rows(event, lineup):
    """Use the same three sources displayed by the event page, including archived pro results."""
    rows = list(lineup)
    for i, bout in enumerate(event.get('promoter_bouts') or []):
        rows.append(dict(bout, anchor=f'promoter-{i}'))
    for i, (winner, opponent, method) in enumerate(event.get('pro_results') or []):
        rows.append(dict(red=winner, blue=opponent, result=f'{winner} defeated {opponent} · {method}',
                         anchor=f'pro-{i}'))
    return rows


def confirmed(rows):
    for row in rows:
        pair = matchup_for(row['red'], row['blue'])
        if pair:
            yield row, pair


def _story_match(article, story_slug, bout, names, name_counts):
    """Trust the editor's pairing first. Never attach an article just by bout number or surname."""
    pair = article.get('poll_pair')
    pairs = article.get('matchup_pairs', [pair] if pair else None)
    if pairs is not None:
        return any({words(name) for name in p} == set(names) for p in pairs if len(p) == 2)
    if story_slug and bout.get('story_slug') == story_slug:
        return True
    red, blue = names
    if not red.strip() or not blue.strip() or red == blue:
        return False
    headline = words(article['title'])
    intro = words(article['title'] + ' ' + (article.get('summary') or ''))
    if red in intro and blue in intro:
        return True
    paragraphs = [words(p) for p in (article.get('body') or '').split('\n\n')]
    if any(red in p and blue in p for p in paragraphs):
        return True
    # An interview often names the opponent only in the body.
    return any(name in headline and name_counts[name] == 1 and
               (article.get('external') or any(opponent in p for p in paragraphs))
               for name, opponent in ((red, blue), (blue, red)))


def is_interview_kind(kind):
    """Editorial interviews and Q&As can also be published as regular stories."""
    kind = (kind or '').strip().casefold()
    return 'interview' in kind or kind == 'q&a'


def matchup_board(event, slug, lineup, stories, interview_key=None, *, ufc=False):
    endpoint = 'event_page' if ufc else 'amateur_event_page'
    base = url_for(endpoint, slug=slug)
    rows = card_rows(event, lineup)
    choices = {}
    by_anchor = {}
    for row, pair in confirmed(rows):
        choice = choices.setdefault(pair.key, dict(row, key=pair.key, red_id=pair.red_id, stories=[], videos=[],
            path=url_for(endpoint, slug=slug, matchup=pair.key, _anchor='matchup')))
        by_anchor[row['anchor']] = choice
    names = {k: (words(b['red']), words(b['blue'])) for k, b in choices.items()}
    counts = Counter(name for p in names.values() for name in p)
    posts = []
    for story_slug, article in stories:
        if story_slug is None:
            key = interview_key(article)
            link = url_for('preview_interview_article', slug=slug, key=key)
            story_id = key.rsplit('-', 1)[-1]
            post = dict(title=article.title, path=link, interview=True, story_id=story_id,
                        interview_kind=article.article_kind,
                        anchor='interview-' + story_id, day=article.published_on)
            pair = matchup_for(article.fighter, article.opponent)
            targets = [pair.key] if pair and article.interview_kind in ('fighter', 'coach') else []
        else:
            link = article['link'] if ufc else url_for('amateur_story', slug=slug, story_slug=story_slug)
            kind = article.get('type') or 'Story'
            post = dict(title=article['title'], path=link, story_id=story_slug, day=article.get('published_on'),
                        anchor=f'event-story-{story_slug}' if ufc else story_slug,
                        interview=not ufc and is_interview_kind(kind),
                        external=article if ufc else None)
            targets = [k for k,b in choices.items() if _story_match(article, story_slug, b, names[k], counts)]
        post.update(position=len(posts), targets=[k for k in targets if k in choices])
        posts.append(post)
        for k in post['targets']:
            choices[k]['stories'].append(post)
    if choices:
        store = current_app.extensions['matchup_videos']
        try:
            videos = store.list(base)
        except (sqlite3.Error, psycopg.Error) as exc:
            current_app.logger.warning('Interview videos unavailable (%s)', type(exc).__name__)
            videos = []
        for video in videos:
            b = choices.get(video['pair_key'])
            if not b:
                continue
            corner = 'red' if video['fighter_id'] == b['red_id'] else 'blue'
            b['videos'].append(dict(video, corner=corner))
    clips = []
    for b in choices.values():
        b['videos'].sort(key=lambda v: v['corner'] != 'red')
        clips.extend(dict(clip, path=b['path']) for clip in b['videos'])
    # Event links open the full, newest-first feed. Only a direct fight link selects a bout.
    requested = request.args.get('matchup') if request.method in ('GET','HEAD') else None
    selected = choices.get(requested)
    # One copy of each headline, in publication order within each group.
    other = [p for p in posts if not selected or selected['key'] not in p['targets']]
    return dict(base=base, bouts=choices, rows=by_anchor, selected=selected, clips=clips,
                interview_count=sum(p['interview'] for p in posts) + len(clips),
                related=selected['stories'] if selected else [], other=other,
                missing=requested is not None and not selected, direct=requested is not None,
                count=len(rows))
