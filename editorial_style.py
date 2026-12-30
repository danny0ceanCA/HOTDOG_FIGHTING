"""House style for automatically published regional coverage."""

import re


HOUSE_STYLE = """Write like a local fight reporter talking to a fan who knows the sport.
Lead with a specific fact or a revealing detail. Put the people and their actions first.
Use plain verbs. Explain why a matchup matters only when the reporting gives you a reason.
A scheduled fight proves a booking, never a result. Describe tension only when the people
involved actually expressed it. Keep direct quotes exact and in context.
Cut clever reveals, instructions to read the listings, generic hype, and gym roll calls.
Say what fighters did instead of telling readers what a roster says. Each paragraph should
add something. Let the facts set the length and stop when they run out. Before returning
the story, edit the headline, deck, headings and prose for these problems."""


ROSTER_FILLER = re.compile(
    r"\b(?:where the corners split|had a (?:[\w’-]+ ){0,3}pairing at|"
    r"(?:the promotion|the program|the promoter) listed [^.?!]{1,100} opposite|"
    r"(?:you (?:had|have|need) to|one must) (?:look|read|scan|check)[^.?!]{0,75}"
    r"(?:gym names|affiliations|fine print|bout sheet|fight card|roster)|"
    r"(?:the real story|the story behind the story|the tale of the tape) (?:lies|is|was|starts) in)\b", re.I)


STOCK_COPY = re.compile(
    r"\b(?:the stage is set for|promises to (?:deliver|be) (?:an? )?(?:explosive|thrilling|unforgettable)|"
    r"only time will tell|a clash (?:of styles )?for the ages|more than just a fight|"
    r"when the cage door (?:closes|locks|shuts),? (?:all bets are off|anything can happen)|"
    r"one matchup to watch is|the listed bout details are|the official lineup describes the matchup|"
    r"the event source describes the fighter this way|the following bout results)\b", re.I)


def needs_edit(*fields):
    """Check authored text, paragraph by paragraph. Callers verify direct quotes separately."""
    for field in fields:
        for block in field.split('\n\n'):
            paragraph = ' '.join(block.split())
            if ROSTER_FILLER.search(paragraph) or STOCK_COPY.search(paragraph):
                return True
            gyms = re.findall(r'\b(?:BJJ|fight team|fight systems|combat sports academy|MMA academy|boxing club)\b',
                              paragraph, re.I)
            if len(gyms) >= 3 and re.search(r'\b(?:pairing|opposite|against|matched up)\b', paragraph, re.I):
                return True
    return False


def article_needs_edit(article):
    return needs_edit(*(article.get(field, '') for field in ('title', 'summary', 'body')))
