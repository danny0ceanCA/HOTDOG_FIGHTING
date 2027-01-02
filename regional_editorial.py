"""Private editorial drafts and local publications for the Regional desk."""

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import sqlite3
import unicodedata
from zoneinfo import ZoneInfo

from flask import abort, current_app, flash, g, has_app_context, redirect, render_template, request, url_for

from amateur_coverage import ARTICLES_BY_EVENT
from nationwide_store import new_staff_byline
from regional_event_aliases import ALIASES_BY_EVENT, REGIONAL_EVENT_ALIASES


STORY_TYPES = ('Card preview', 'Report', 'Feature', 'Q&A', 'Results')
PUBLIC_FIELDS = ('title', 'type', 'summary', 'body')
PACIFIC = ZoneInfo('America/Los_Angeles')

# Older articles sometimes include a bibliography in the prose as well as in
# the private sources field. Only recognize standalone labels, never sentences
# like "Sources confirmed the rematch" or headings like "Sources of strength".
_SOURCE_LABEL = re.compile(
    r'[*_]{0,2}(?:(?:reporting|article|official|primary)\s+)?'
    r'(?:sources?|references?|citations?|bibliography)'
    r'(?:\s+(?:used|consulted|cited|notes|for this (?:story|article)|(?:and|&) (?:links|notes|references)))?'
    r'[*_]{0,2}\s*(?::.*|[–—-]\s+.*|\.)?', re.IGNORECASE)
_HEADING = re.compile(r'(#{1,6})\s+')


def without_sources(text):
    """Exclude source sections from reader copy without rewriting saved stories."""
    if not text:
        return text
    lines = []
    hidden_level = 0
    for line in text.splitlines():
        label = line.strip()
        heading = _HEADING.match(label)
        level = len(heading[1]) if heading else 0
        if hidden_level:
            if not level or level > hidden_level:
                continue
            hidden_level = 0
        if heading:
            label = label[heading.end():].rstrip('#').rstrip()
        if _SOURCE_LABEL.fullmatch(label):
            hidden_level = level or 6
            while lines and lines[-1].strip() in ('', '---', '***', '___'):
                lines.pop()
            if lines:
                lines.append('')
            continue
        lines.append(line)
    return '\n'.join(lines).rstrip()


def publication_time(story):
    if value := story.get('published_at'):
        try:
            stamp = datetime.fromisoformat(value)
            return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    if day := story.get('published_on'):
        try:
            return datetime.fromisoformat(str(day)).replace(tzinfo=PACIFIC)
        except ValueError:
            pass
    return datetime.min.replace(tzinfo=timezone.utc)


def released_stories(stories):
    now = datetime.now(timezone.utc)
    return {key: story for key, story in stories.items()
            if not story.get('scheduled') or publication_time(story) <= now}


class EditConflict(Exception):
    pass


def story_key(title):
    ascii_title = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode('ascii')
    return re.sub('[^a-z0-9]+', '-', ascii_title.lower()).strip('-')[:96].rstrip('-')


def _seed_record(seed):
    if seed is None:
        return None
    return dict(version=0, draft=seed, live=seed, first_day=seed.get('published_on'))


def _record(row):
    return dict(version=row['version'], draft=json.loads(row['draft']),
                live=json.loads(row['live']) if row['live'] else None, first_day=row['first_day'])


class LocalArticles:
    def __init__(self, db_file):
        self.db_file = db_file
        with closing(self.connect()) as conn, conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS local_regional_articles (
                event_slug TEXT NOT NULL, story_slug TEXT NOT NULL, version INTEGER NOT NULL,
                draft TEXT NOT NULL, live TEXT, first_day TEXT, PRIMARY KEY(event_slug, story_slug))''')

    def connect(self):
        conn = sqlite3.connect(self.db_file, timeout=8)
        conn.row_factory = sqlite3.Row
        return conn

    def worklist(self, event_slug):
        records = {key: _seed_record(story) for key, story in ARTICLES_BY_EVENT.get(event_slug, {}).items()}
        with closing(self.connect()) as conn:
            for row in conn.execute('SELECT * FROM local_regional_articles WHERE event_slug=? ORDER BY story_slug', (event_slug,)):
                records[row['story_slug']] = _record(row)
        return records

    def public(self, event_slug=None):
        seeds = ARTICLES_BY_EVENT if event_slug is None else {event_slug: ARTICLES_BY_EVENT.get(event_slug, {})}
        result = {slug: released_stories(stories) for slug, stories in seeds.items()}
        sql = 'SELECT event_slug, story_slug, live FROM local_regional_articles'
        with closing(self.connect()) as conn:
            rows = conn.execute(sql) if event_slug is None else conn.execute(sql + ' WHERE event_slug=?', (event_slug,))
            for slug, key, live in rows:
                stories = result.setdefault(slug, {})
                if live is None:
                    stories.pop(key, None)
                else:
                    article = json.loads(live)
                    seed = stories.get(key)
                    if seed and seed.get('published_at'):
                        article.setdefault('published_at', seed['published_at'])
                    if article != seed:
                        article['_local_publication'] = True
                    stories[key] = article
        return result

    def write(self, slug, key, fields, *, create, version, action):
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            row = conn.execute('SELECT * FROM local_regional_articles WHERE event_slug=? AND story_slug=?',
                               (slug, key)).fetchone()
            before = _record(row) if row else _seed_record(ARTICLES_BY_EVENT.get(slug, {}).get(key))
            if create and before is not None:
                raise EditConflict('That article link already exists on this card. Choose a different link name.')
            if not create and (before is None or before['version'] != version):
                raise EditConflict('This article has changed. Open the latest version before saving your edits.')
            previous = before or dict(draft={}, live=None, first_day=None, version=0)
            draft = {**previous['draft'], **fields}
            live = previous['live']
            day = previous['first_day']
            if action == 'publish':
                if day is None:
                    now = datetime.now(timezone.utc)
                    day = now.astimezone(PACIFIC).date().isoformat()
                    draft['published_at'] = now.isoformat()
                    if not draft.get('staff_pen_name'):
                        draft['staff_pen_name'] = new_staff_byline()
                draft['published_on'] = day
                live = draft
            elif action == 'withdraw':
                if live is None:
                    raise EditConflict('This article is already private.')
                live = None
            conn.execute('''INSERT INTO local_regional_articles VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_slug, story_slug) DO UPDATE SET version=excluded.version, draft=excluded.draft,
                live=excluded.live, first_day=excluded.first_day''',
                         (slug, key, previous['version'] + 1, json.dumps(draft),
                          json.dumps(live) if live is not None else None, day))


def seeded_catalog():
    return {slug: released_stories(stories) for slug, stories in ARTICLES_BY_EVENT.items()}


def _event_stories(slug, read):
    """Use the same story keys for the feed, event page and old article links."""
    stories = dict(read(slug))
    destinations, origins = {}, {}
    inherited = [(alias, key, article) for alias in ALIASES_BY_EVENT.get(slug, ())
                 for key, article in read(alias).items()]
    # Never let a generated suffix take another article's original path.
    reserved = set(stories) | {key for _, key, _ in inherited}
    for alias, key, article in inherited:
        target = key
        if key in stories:
            if stories[key] == article:
                destinations[alias, key] = key
                continue
            # Independent cards often both publish "regional-card-preview".
            # The old event and story IDs stay stable when a headline is edited.
            suffix = sha256(f'{alias}/{key}'.encode()).hexdigest()[:12]
            base = f"{key[:78].rstrip('-')}-{suffix}"
            target = base
            counter = 2
            while target in reserved:
                target = f'{base}-{counter}'
                counter += 1
            reserved.add(target)
        destinations[alias, key] = target
        origins[target] = (alias, key)
        stories[target] = article
    return stories, destinations, origins


def alias_story_key(alias, key):
    primary = REGIONAL_EVENT_ALIASES[alias]
    stories, destinations, _ = _event_stories(primary, _public_articles)
    return destinations.get((alias, key), key if key in stories else None)


def story_origin(slug, key):
    if slug not in ALIASES_BY_EVENT:
        return slug, key
    _, _, origins = _event_stories(slug, _public_articles)
    return origins.get(key, (slug, key))


def published_catalog():
    store = current_app.extensions.get('local_articles') if has_app_context() else None
    catalog = store.public() if store else seeded_catalog()
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        all_articles = g.nationwide_articles if 'nationwide_articles' in g else nationwide.articles()
        for slug, stories in all_articles.items():
            catalog.setdefault(slug, {}).update(stories)
    if has_app_context():
        g.regional_articles = catalog
    primary_catalog = {slug: stories for slug, stories in catalog.items() if slug not in REGIONAL_EVENT_ALIASES}
    for canonical, aliases in ALIASES_BY_EVENT.items():
        if any(catalog.get(alias) for alias in aliases):
            primary_catalog[canonical] = _event_stories(canonical, lambda slug: catalog.get(slug, {}))[0]
    return primary_catalog


def public_articles(slug):
    return _event_stories(slug, _public_articles)[0]


def _public_articles(slug):
    store = current_app.extensions.get('local_articles') if has_app_context() else None
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        if 'regional_articles' not in g:
            g.regional_articles = {}
        if slug not in g.regional_articles:
            seeds = store.public(slug)[slug] if store else released_stories(ARTICLES_BY_EVENT.get(slug, {}))
            shared = g.nationwide_articles if 'nationwide_articles' in g else nationwide.articles(slug)
            g.regional_articles[slug] = {**seeds, **shared.get(slug, {})}
        return g.regional_articles[slug]
    if store is None:
        return released_stories(ARTICLES_BY_EVENT.get(slug, {}))
    if 'regional_articles' not in g:
        g.regional_articles = {}
    if slug not in g.regional_articles:
        g.regional_articles[slug] = store.public(slug)[slug]
    return g.regional_articles[slug]


def register_local_editorial(app, require_owner, resolve_event):
    store = LocalArticles(app.config['DB_FILE'])
    app.extensions['local_articles'] = store

    def event_for(slug):
        require_owner()
        event = resolve_event(app.config['DB_FILE'], slug)
        if event is None:
            abort(404)
        return event

    @app.get('/interview-desk/<slug>/articles')
    def desk_articles(slug):
        event = event_for(slug)
        return render_template('local_desk.html', view='articles', slug=slug, event=event, stories=store.worklist(slug))

    @app.route('/interview-desk/<slug>/articles/new', methods=['GET', 'POST'])
    def desk_article_new(slug):
        return edit(slug, None)

    @app.route('/interview-desk/<slug>/articles/<story_slug>/edit', methods=['GET', 'POST'])
    def desk_article_edit(slug, story_slug):
        return edit(slug, story_slug)

    @app.get('/interview-desk/<slug>/articles/<story_slug>/preview')
    def desk_article_preview(slug, story_slug):
        event = event_for(slug)
        record = store.worklist(slug).get(story_slug)
        if record is None:
            abort(404)
        return render_template('amateur_story.html', event=event, event_slug=slug, article=record['draft'],
                               draft_editor=url_for('desk_article_edit', slug=slug, story_slug=story_slug))

    def edit(slug, key):
        event = event_for(slug)
        record = store.worklist(slug).get(key) if key else None
        if key and record is None:
            abort(404)
        fields = record['draft'].copy() if record else dict(title='', type='Card preview', body='', summary='')
        url_key = key or ''
        version = record['version'] if record else 0
        types = list(STORY_TYPES)
        if fields['type'] not in types:
            types.append(fields['type'])

        def form(error='', status=200):
            return render_template('local_desk.html', view='article_edit', slug=slug, event=event, story_slug=key,
                                   fields=fields, article_types=types, record=record, url_key=url_key,
                                   version=version, error=error, conflict=status == 409 and key is not None), status

        if request.method == 'GET':
            return form()
        action = request.form.get('action')
        if action not in ('save', 'publish', 'withdraw') or (action == 'withdraw' and not key):
            abort(400)
        version = request.form.get('version', type=int)
        if version is None or version < 0 or (not key and version != 0):
            abort(400)
        if action != 'withdraw':
            fields.update({field: request.form.get(field, '').strip() for field in PUBLIC_FIELDS})
            url_key = key or request.form.get('story_slug', '').strip() or story_key(fields['title'])
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', url_key) or len(url_key) > 96:
                return form('Use up to 96 lowercase letters, numbers and hyphens for the link name.', 422)
            if (not 0 < len(fields['title']) <= 240 or fields['type'] not in types or
                    len(fields['summary']) > 1000 or len(fields['body']) > 16000):
                return form('Enter a headline, select an article type and check the length of each field.', 422)
            if action == 'publish' and not fields['body']:
                return form('Add the article body before publishing.', 422)
        try:
            store.write(slug, url_key, fields if action != 'withdraw' else {},
                        create=key is None, version=version, action=action)
        except EditConflict as error:
            return form(str(error), 409)
        flash({'save':'Article draft saved.', 'publish':'Article published in the local preview.',
               'withdraw':'Article withdrawn. Its draft and discussion have been retained.'}[action])
        return redirect(url_for('desk_article_edit', slug=slug, story_slug=url_key), code=303)
