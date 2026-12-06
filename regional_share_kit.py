"""Build promotional copy from a published interview and its verified guest quotes."""
from interview_articles import guest_answers, quotes_match_guest
from regional_corners import published_quotes


def share_kit_copy(item, event_title):
    answers = guest_answers(item)
    quote = next((quote for quote in published_quotes(item.body) if len(quote) <= 220
                  and quotes_match_guest('', f'“{quote}”', answers)), '')
    kind = 'Fighter interview' if item.interview_kind == 'fighter' else item.article_kind
    guest = item.participant_name
    subject = (f'on {item.fighter} vs. {item.opponent} at {event_title}' if item.interview_kind == 'coach'
               else f'for {event_title}')
    if quote:
        graphic = f'“{quote}”'
        caption = f'{graphic} — {guest}\n\n{kind} {subject} on Hotdog Fighting.'
    else:
        graphic = item.title
        caption = f'{item.title}\n\n{kind} with {guest} {subject} on Hotdog Fighting.'
    return dict(graphic=graphic, caption=caption, kind=kind, guest=guest, has_quote=bool(quote))
