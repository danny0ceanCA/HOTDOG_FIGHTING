"""Side-by-side excerpts from the published features for one confirmed bout."""

import re


MATCHUP_QUESTION = 'What do you think your opponent is underestimating about you?'
QUESTION_HEADING = '## ' + MATCHUP_QUESTION
QUOTE_BLOCK = re.compile(r'^“([^“”\r\n]+)”$')


def published_quotes(body):
    """Read the standalone quote paragraphs used by the published feature format."""
    return [match[1] for block in (body or '').split('\n\n')
            if (match := QUOTE_BLOCK.fullmatch(block.strip()))]


def matchup_answers(transcript):
    answers = []
    answering = False
    for speaker, text in transcript:
        text = ' '.join(text.split())
        if speaker == 'Interviewer':
            answering = text.casefold().rstrip(' .?!') == MATCHUP_QUESTION[:-1].casefold()
        elif speaker == 'Fighter' and answering:
            answers.append(text)
    return answers


def verified_corner(body, transcript):
    """Return a public excerpt and its question match, never the source turns."""
    quotes = published_quotes(body)
    if not quotes or not transcript:
        return '', False
    answers = [' '.join(text.split()) for speaker, text in transcript if speaker == 'Fighter']
    shared_answers = matchup_answers(transcript)
    fallback = ''
    for quote in quotes:
        excerpt = re.compile(r'(?<!\w)' + re.escape(quote) + r'(?!\w)')
        if any(excerpt.search(answer) for answer in shared_answers):
            return quote, True
        if not fallback and any(excerpt.search(answer) for answer in answers):
            fallback = quote
    return fallback, False


def lineup_corners(lineup, interviews):
    """Both inputs are already scoped to this event by the public page."""
    by_pair = {(item.fighter, item.opponent): item for item in interviews if item.interview_kind == 'fighter'}
    matchups = []
    for bout in lineup:
        red, blue = bout['red'], bout['blue']
        corners = []
        for fighter, opponent in ((red, blue), (blue, red)):
            item = by_pair.get((fighter, opponent))
            if item and item.corner_quote:
                corners.append(dict(item=item, quote=item.corner_quote, answered=item.corner_answered))
        if corners:
            matchups.append(dict(bout=bout, corners=corners,
                                 question=MATCHUP_QUESTION if all(c['answered'] for c in corners) else None))
    return matchups
