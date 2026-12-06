"""Build promotional copy from a published interview and its verified guest quotes."""
from interview_articles import guest_answers, quotes_match_guest
from regional_corners import published_quotes


def share_kit_copy(item, event_title):
    answers = guest_answers(item)
    quote = next((quote for quote in published_quotes(item.body) if len(quote) <= 220
                  and quotes_match_guest('', f'“{quote}”', answers)), '')
    kind = 'Promoter Preview' if item.interview_kind == 'promoter' else 'Fighter interview'
    if quote:
        graphic = f'“{quote}”'
        caption = f'{graphic} — {item.fighter}\n\n{kind} for {event_title} on Hotdog Fighting.'
    else:
        graphic = item.title
        caption = f'{item.title}\n\n{kind} with {item.fighter} for {event_title} on Hotdog Fighting.'
    return dict(graphic=graphic, caption=caption, kind=kind, guest=item.fighter, has_quote=bool(quote))
