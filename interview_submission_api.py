"""Validate on-record interview material submitted by an authorized contributor."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re

from interview_articles import timestamp
from interview_storage import Interview


def submission_text(data, field, limit):
    value = data.get(field, '')
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 and c not in '\n\r\t' for c in value):
        raise ValueError(f'{field} must be text within {limit:,} characters.')
    return value.strip()


def submitted_interview(payload, slug, sport, contributor):
    reference = submission_text(payload, 'submission_id', 100)
    guest = ' '.join(submission_text(payload, 'guest', 100).split())
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', reference) or not guest or sport not in ('boxing', 'mma'):
        raise ValueError('Provide submission_id, guest, and a supported sport or event.')
    if payload.get('on_record') is not True:
        raise ValueError('Confirm the material is on the record with on_record: true.')
    role = ' '.join(submission_text(payload, 'role', 100).split())
    summary = submission_text(payload, 'summary', 12000)
    transcript = payload.get('transcript', '')
    turns = []
    if isinstance(transcript, list):
        if len(transcript) > 200:
            raise ValueError('Use up to 200 transcript turns.')
        for turn in transcript:
            if not isinstance(turn, dict) or turn.get('speaker') not in ('guest', 'interviewer'):
                raise ValueError('Transcript turns need speaker guest or interviewer, and text.')
            line = submission_text(turn, 'text', 6000)
            if not line:
                raise ValueError('Transcript turns cannot be empty.')
            turns.append((turn['speaker'].capitalize(), line))
        transcript = ''
    else:
        transcript = submission_text(payload, 'transcript', 48000)
    material = ' '.join([summary, transcript, *(line for speaker, line in turns if speaker == 'Guest')])
    if len(material.split()) < 25:
        raise ValueError('Provide at least 25 words of on-record interview material.')
    data = [guest, role, sport, summary, transcript, turns]
    identity = sha256(json.dumps([contributor, slug, reference]).encode()).hexdigest()
    fingerprint = sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest()
    now = datetime.now(timezone.utc)
    started = timestamp(now)
    return Interview(guest, '', interview_kind='standalone', guest_id=identity, guest_role=role, sport=sport,
                     submitted_by=contributor, submission_fingerprint=fingerprint, source_summary=summary,
                     source_transcript=transcript, transcript=turns, title=f'Interview with {guest}',
                     status='Draft ready', auto_publish_consent=True, drafted_at=started,
                     article_state='queued', article_run_after=started, publish_after=timestamp(now + timedelta(hours=1)))
