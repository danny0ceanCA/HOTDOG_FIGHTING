"""Owner controls for private invites and local research handoffs."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from secrets import compare_digest

from flask import abort, flash, redirect, render_template, request, url_for

from fighter_brief_submission import brief_payload
from interview_storage import FighterBrief, Interview, STANDALONE_SLUG
from regional_discussion import STORAGE_ERRORS
from regional_polls import matchup_for


def _brief_version(fighter, opponent, brief):
    values = [fighter, opponent, brief.text if brief else None, str(brief.verified_on) if brief else None]
    return sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def _editable_brief(brief):
    text = brief.text if brief else ''
    day = brief.verified_on.isoformat() if brief and brief.verified_on else ''
    background, separator, leads = text.rpartition('\n\nInterview leads:\n')
    if separator and day:
        questions, source_header, sources = leads.rpartition(f'\n\nSources checked {day}:\n')
        if source_header:
            return dict(background=background, questions=questions, sources=sources, verified_on=day)
    return dict(background=text, questions='', sources='', verified_on=day)


def register_owner_research(app, get_store, desk_event, roster, require_owner):
    @app.route('/interview-desk/<slug>/research', methods=['GET', 'POST'])
    def desk_research(slug):
        require_owner()
        event = desk_event(slug)
        pairs = roster(slug)
        holds = {frozenset(pair) for pair in event.get('research_holds', ())}
        request_pairs = [pair for pair in pairs if frozenset(pair) not in holds]
        raw = request.form.get('briefs', '')

        def render(error='', status=200):
            return render_template('local_desk.html', view='research', slug=slug, event=event,
                                   pairs=pairs, request_pairs=request_pairs,
                                   held_count=(len(pairs) - len(request_pairs)) // 2,
                                   raw=raw, error=error), status

        if request.method == 'GET':
            return render()
        try:
            updates, mismatches = brief_payload(raw, dict(pairs), event_slug=slug)
        except json.JSONDecodeError:
            return render('Paste the JSON object returned by Dot.', 400)
        except ValueError as error:
            return render(str(error), 422)
        if not updates:
            return render('No fighter and opponent pairs match this card. Check the current roster.', 422)
        try:
            changed = get_store().submit_briefs(slug, updates)
        except STORAGE_ERRORS:
            return render('Research storage is temporarily unavailable. Your batch is still in the form.', 503)
        summary = f'{changed} of {len(updates)} matched briefs saved. Older or unchanged briefs are skipped.'
        if mismatches:
            names = ', '.join(mismatches[:5]) + ('…' if len(mismatches) > 5 else '')
            summary += f' Skipped {len(mismatches)} unmatched: {names}.'
        flash(summary)
        return redirect(url_for('interview_desk', event=slug, _anchor='briefs'), code=303)


def register_owner_brief_editor(app, get_store, desk_event, require_owner, *, numbered_roster, pair_guard):
    app.config['REGIONAL_RESEARCH_CONTROLS'] = True

    @app.route('/interview-desk/<slug>/fighters/<int:number>/brief', methods=['GET', 'POST'])
    def desk_fighter_brief(slug, number):
        require_owner()
        event = desk_event(slug)
        numbered = numbered_roster(slug)
        if number not in numbered:
            abort(404)
        fighter, opponent = numbered[number]
        if not matchup_for(fighter, opponent):
            abort(404)
        opponents = {fighter: opponent}
        if request.args.get('fighter', fighter) != fighter or request.args.get('opponent', opponent) != opponent:
            abort(409, 'The matchup changed. Reopen the fighter from the current roster.')
        store = get_store()
        current = store.brief_records(slug, opponents=opponents).get(fighter)
        version = _brief_version(fighter, opponent, current)
        fields = _editable_brief(current)
        from_outreach = request.args.get('from') == 'outreach' and 'desk_fighter_outreach' in app.view_functions
        return_url = (url_for('desk_fighter_outreach', slug=slug, matchup=pair_guard(fighter, opponent),
                              _anchor='fighter-brief') if from_outreach else
                      url_for('interview_desk', event=slug, _anchor=f'fighter-{number}'))
        if request.method == 'POST':
            fields = {key: request.form.get(key, '').strip() for key in fields}

        def render(error='', status=200):
            # On conflict the submitted version must stay stale until the editor reloads.
            form_version = request.form.get('version', '') if request.method == 'POST' else version
            return render_template('local_desk.html', view='brief', slug=slug, event=event, fighter=fighter,
                                   opponent=opponent, fields=fields, number=number, version=form_version,
                                   brief_return_url=return_url, brief_source='outreach' if from_outreach else None,
                                   error=error, conflict=status == 409), status

        if request.method == 'GET':
            return render()
        conflict = 'The brief or matchup changed after you opened it. Reopen the current brief before saving.'
        if request.form.get('version') != version:
            return render(conflict, 409)
        row = dict(fields, fighter=fighter, opponent=opponent)
        for key in ('questions', 'sources'):
            row[key] = [line.strip() for line in fields[key].splitlines() if line.strip()]
        try:
            if not any(row[field] for field in ('questions', 'sources', 'verified_on')):
                if not 0 < len(row['background']) <= 1200:
                    raise ValueError('Enter up to 1,200 characters of fighter background.')
                replacement = FighterBrief(opponent, row['background'])
            else:
                updates, _ = brief_payload(json.dumps({'briefs': [row]}), opponents)
                replacement = updates[fighter]
            if not store.replace_brief(slug, fighter, current, replacement):
                return render(conflict, 409)
        except ValueError as error:
            return render(str(error), 422)
        except STORAGE_ERRORS:
            return render('Research storage is unavailable. Your changes are still in the form.', 503)
        flash(f'Brief saved for {fighter}.')
        return redirect(return_url, code=303)


def register_invite_controls(app, get_store, require_owner, numbered_roster):
    @app.template_global()
    def desk_invite_version(item):
        return sha256(item.nonce.encode()).hexdigest()

    @app.post('/interview-desk/<slug>/manage-invite')
    def desk_invite_control(slug):
        require_owner()
        standalone = slug == STANDALONE_SLUG
        numbers = {} if standalone else {pair: number for number, pair in numbered_roster(slug).items()}
        action = request.form.get('action')
        if action not in {'revoke', 'replace'}:
            abort(400)
        pair = (request.form.get('fighter', ''), request.form.get('opponent', ''))
        version = request.form.get('version', '').encode()
        with get_store().card(slug, write=True) as entries:
            item = entries.get(pair)
            if (not item or item.status != 'Invited' or item.expired
                    or not compare_digest(version, desk_invite_version(item).encode())):
                abort(409, 'This invitation changed or was claimed. Reopen the fighter from the desk.')
            if standalone != (item.interview_kind == 'standalone'):
                abort(404)
            if item.interview_kind not in ('fighter', 'coach', 'standalone') and not app.config.get('INTERVIEW_PREVIEW'):
                abort(409, 'This control is for fighter and coach invitations.')
            bout = (item.fighter, item.opponent)
            if action == 'replace' and not standalone and (bout not in numbers or item.interview_kind == 'promoter'):
                abort(409, 'The matchup changed. Use the current roster to create the next invite.')
            now = datetime.now(timezone.utc).isoformat()
            if action == 'revoke':
                item.revoked_at = now
            else:
                # Replace the one unused reservation in place, including at a full cap.
                entries[pair] = Interview(*bout, interview_kind=item.interview_kind, coach_name=item.coach_name,
                                          interview_minutes=item.interview_minutes, invited_at=now,
                                          guest_id=item.guest_id, guest_role=item.guest_role, topic=item.topic,
                                          sport=item.sport, coverage_state=item.coverage_state)
        if standalone:
            flash(f'Private link { "revoked" if action == "revoke" else "replaced" } for {item.fighter}.')
            return redirect(url_for('standalone_desk', _anchor='guest-' + item.guest_id), code=303)
        if action == 'revoke':
            flash(f'Invite revoked for {item.participant_name}. Its interview spot is available again.')
        else:
            flash(f'New private link created for {item.participant_name}. Copy the updated message for the promoter.')
        anchor = f'fighter-{numbers[bout]}' if bout in numbers else 'previous-matchups'
        return redirect(url_for('interview_desk', event=slug, _anchor=anchor), code=303)
