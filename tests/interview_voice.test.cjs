const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/interview_voice.js'), 'utf8');

test('overlapping speech keeps each speaker’s words intact and a genuine handoff starts a new turn', async () => {
    const call = interview();
    await call.start();
    const say = (speaker, delta, start_ms, end_ms) => call.event(
        'session.' + speaker + '_transcript.delta', {delta, start_ms, end_ms});
    say('input', 'I was un', 100, 330);
    say('output', 'Mm', 250, 340);
    say('input', 'der', 325, 410);
    say('output', '-hmm.', 341, 450);
    // Fragment timestamps are approximate. The two syllables arrived in this order.
    say('input', 'prepared.', 320, 575);
    // The brief question and response occur in the clear, under 1.4 seconds apart.
    say('output', ' How so?', 660, 800);
    say('input', ' I forgot my gear.', 850, 1150);
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, [
        ['Promoter', 'I was underprepared.'], ['Interviewer', 'Mm-hmm.'],
        ['Interviewer', ' How so?'], ['Promoter', ' I forgot my gear.'],
    ]);
});

test('a guest starting their answer early still keeps quick questions, answers, and repeated words separate', async () => {
    const call = interview();
    await call.start();
    const say = (speaker, delta, start_ms, end_ms) => call.event(
        'session.' + speaker + '_transcript.delta', {delta, start_ms, end_ms});
    say('output', 'When', 10, 90);
    say('input', 'Right', 100, 160);
    say('input', ' right now.', 160, 350);
    say('output', '?', 170, 180);
    say('output', ' Where?', 360, 560);
    say('input', ' Here.', 580, 750);
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, [
        ['Interviewer', 'When?'], ['Promoter', 'Right right now.'],
        ['Interviewer', ' Where?'], ['Promoter', ' Here.'],
    ]);
});

test('a clear question between two unpunctuated guest answers separates the answers', async () => {
    const call = interview();
    await call.start();
    const say = (speaker, delta, start_ms, end_ms) => call.event(
        'session.' + speaker + '_transcript.delta', {delta, start_ms, end_ms});
    say('input', 'Good', 0, 300);
    say('output', 'Who helped?', 320, 750);
    say('input', 'My brother', 770, 1200);
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, [
        ['Promoter', 'Good'], ['Interviewer', 'Who helped?'], ['Promoter', 'My brother'],
    ]);
});

function element() {
    return {dataset: {}, addEventListener(type, handler) { this[type] = handler; },
        dispatchEvent(event) { this[event.type]?.(event); }};
}

test('a space sent on its own survives pauses between words and final submission', async () => {
    const call = interview();
    await call.start();
    for (const [delta, start_ms] of [['Every', 0], [' ', 2000], ['Tuesday.', 4000]]) {
        call.event('session.input_transcript.delta', {delta, start_ms, end_ms: start_ms + 150});
    }
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.equal(call.posts[0].transcript.map(([, text]) => text).join(''), 'Every Tuesday.');
});

function interview({auto = true, demo = false, connect, upload, acquireReplacement, createRetryPeer, storage = new Map(), nonce = 'first-call',
                    recovery = false, receipt = false, checkpoint, serverCheckpoint, speaker = 'Promoter'} = {}) {
    const elements = new Map();
    const document = {getElementById(id) {
        if (!elements.has(id)) elements.set(id, element());
        return elements.get(id);
    }};
    const get = id => document.getElementById(id);
    const window = element();
    const panel = get('voice-interview');
    panel.dataset = {speaker, connect: '/interview/voice-session'};
    const form = get('voice-submission');
    form.dataset.receiptKey = nonce;
    form.dataset.receiptUrl = '/interview/thanks';
    form.hidden = true;
    form.dataset.checkpointUrl = '/interview/checkpoint';
    form.elements = {csrf: {value: 'test'}, sequence: {value: ''}};
    if (serverCheckpoint) get('voice-checkpoint').textContent = JSON.stringify(serverCheckpoint);
    form.action = '/interview';
    form.querySelector = () => get('submit');
    if (auto) form.dataset.thanks = '/interview/thanks';
    if (demo) {
        form.dataset = {demo: nonce, receiptUrl: '/interview/demo-complete'};
        form.elements.demo_outcome = {value: 'interrupted'};
    }
    const channel = {...element(), readyState: 'open', sent: [], close() { this.readyState = 'closed'; },
        send(message) { this.sent.push(JSON.parse(message)); }};
    const media = {...element(), readyState: 'live', stopped: false, stop() { this.stopped = true; this.readyState = 'ended'; }};
    const stream = {getAudioTracks: () => [media], getTracks: () => [media]};
    let micRequests = 0;
    const sender = {track: media, async replaceTrack(next) { this.track = next; }};
    const peer = {...element(), iceGatheringState: 'complete', createDataChannel: () => channel,
        createOffer: async () => ({sdp: 'v=0'}), async setLocalDescription(offer) { this.localDescription = offer; },
        async setRemoteDescription(answer) { this.answer = answer; }, getStats: async () => new Map(),
        addTrack() { return sender; }, close() { this.closed = true; }};
    let peerRequests = 0;
    window.RTCPeerConnection = function () {
        return ++peerRequests > 1 && createRetryPeer ? createRetryPeer(peer, channel) : peer;
    };
    const timers = new Map();
    let timerId = 0, now = 0;
    const timer = (handler, delay) => { timers.set(++timerId, {handler, delay}); return timerId; };
    const posts = [], checkpoints = [];
    const fetch = async (url, options) => {
        if (url === panel.dataset.connect) {
            if (connect) return connect(options);
            return {ok: true, json: async () => ({seconds_remaining: 360, sdp: 'answer'})};
        }
        if (url === form.dataset.checkpointUrl) {
            checkpoints.push({sequence: Number(options.body.get('sequence')), transcript: JSON.parse(options.body.get('transcript'))});
            if (checkpoint) return checkpoint(options);
            return {ok: true, status: 204};
        }
        posts.push(demo ? {outcome: options.body.get('demo_outcome'), transcript: options.body.get('transcript')}
            : {options, transcript: JSON.parse(get('voice-transcript').value)});
        if (upload) return upload();
        return {ok: true, redirected: true, url: 'https://example.test' + form.dataset.receiptUrl};
    };
    window.location = {assign(url) { this.assigned = url; }};
    window.sessionStorage = {getItem: k => storage.get(k) || null, setItem: (k, v) => storage.set(k, v),
        removeItem: k => storage.delete(k)};
    get('interview-receipt').dataset.receiptKey = nonce;
    const rendered = {...element(), getElementById(id) {
        if (id === 'interview-receipt') return receipt ? get(id) : null;
        if (demo && id === 'voice-transcript') return null;
        if (receipt || recovery && !['voice-interview', 'voice-submission', 'voice-transcript', 'voice-status',
            'voice-checkpoint', 'captured-answers', 'captured-turns'].includes(id)) return null;
        return get(id);
    }};
    const environment = {document: rendered, window, URL, navigator: {mediaDevices: {
        getUserMedia: async () => ++micRequests === 1 || !acquireReplacement ? stream : acquireReplacement()
    }},
        RTCPeerConnection: window.RTCPeerConnection, fetch, AbortController, DOMException, Blob,
        CustomEvent: class { constructor(type, init) { this.type = type; Object.assign(this, init); } },
        FormData: class {
            fields = new Map();
            constructor(source) {
                for (const [key, input] of Object.entries(source?.elements ?? {})) this.set(key, input.value);
            }
            set(key, value) { this.fields.set(key, value); }
            get(key) { return this.fields.get(key); }
        },
        performance: {now: () => now}, setTimeout: timer, setInterval: timer,
        clearTimeout: id => timers.delete(id), clearInterval: id => timers.delete(id)};
    vm.runInNewContext(script, environment);
    return {get, peer, window, document: rendered, media, sender, channel, posts, checkpoints, start: () => get('start-voice').click(),
        event: (type, details = {}) => channel.message({data: JSON.stringify({type, ...details})}),
        fire(delay, elapsed) {
            now = elapsed;
            const scheduled = [...timers.values()].find(t => t.delay === delay);
            assert.ok(scheduled, 'a timer is scheduled for ' + delay);
            scheduled.handler();
        }};
}

test('a broken demo connection reports interruption without submitting any speech', async () => {
    const storage = new Map();
    const call = interview({demo: true, storage, speaker: 'Demo'});
    await call.start();
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 0, end_ms: 300});
    call.event('session.input_transcript.delta', {delta: 'Test answer', start_ms: 310, end_ms: 500});
    call.peer.connectionState = 'failed';
    call.peer.connectionstatechange();
    await new Promise(setImmediate);
    assert.deepEqual(call.posts, [{outcome: 'interrupted', transcript: undefined}]);
    assert.equal(storage.size, 0);
    assert.equal(call.checkpoints.length, 0);
});

test('demo start can retry a confirmed refusal but stays locked on an uncertain setup failure', async () => {
    for (const retryable of [true, false]) {
        const call = interview({demo: true, connect: async () => ({
            ok: false, status: retryable ? 429 : 502,
            json: async () => ({error: 'Voice setup failed.', retryable}),
        })});
        await call.start();
        assert.equal(call.get('start-voice').disabled, !retryable);
        assert.equal(call.media.stopped, true);
        assert.equal(call.posts.length, 0);
    }
});

test('a late close event from a refused setup cannot end the replacement call', async () => {
    let attempts = 0;
    let newPeer, newChannel;
    const newTrack = {...element(), readyState: 'live', stop() {}};
    const call = interview({demo: true, connect: async () => ++attempts === 1 ?
        {ok: false, status: 429, json: async () => ({retryable: true})} :
        {ok: true, json: async () => ({seconds_remaining: 120, sdp: 'answer'})},
    acquireReplacement: async () => ({getAudioTracks: () => [newTrack], getTracks: () => [newTrack]}),
    createRetryPeer(peer, channel) {
        newChannel = {...channel, readyState: 'open'};
        newPeer = {...peer, closed: false, createDataChannel: () => newChannel, addTrack: track => ({track})};
        return newPeer;
    }});
    await call.start();
    await call.start();
    const closed = call.channel.close;
    closed.call(call.channel, {type: 'close'});
    assert.equal(newPeer.closed, false);
    assert.equal(newChannel.readyState, 'open');
    assert.equal(call.posts.length, 0);
});

test('a demo ends as interrupted if Hotdog stays silent after one greeting retry', async () => {
    const call = interview({demo: true, speaker: 'Demo'});
    await call.start();
    call.event('session.started');
    call.fire(8000, 8000);
    assert.equal(call.channel.sent.length, 1);
    call.fire(10000, 18000);
    await new Promise(setImmediate);
    assert.equal(call.media.stopped, true);
    assert.deepEqual(call.posts, [{outcome: 'interrupted', transcript: undefined}]);
});

test('a stalled demo startup closes the microphone and reports an interruption', async () => {
    const call = interview({demo: true});
    await call.start();
    call.fire(15000, 15000);
    await new Promise(setImmediate);
    assert.equal(call.media.stopped, true);
    assert.equal(call.peer.closed, true);
    assert.deepEqual(call.posts, [{outcome: 'interrupted', transcript: undefined}]);
});

test('Hotdog speaking makes the demo ready even when the start event was missed', async () => {
    const call = interview({demo: true, speaker: 'Demo'});
    call.get('end-voice').disabled = true;
    await call.start();
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 0, end_ms: 300});
    assert.equal(call.get('end-voice').disabled, false);
    call.fire(250, 15000);
    assert.equal(call.media.stopped, false);
    assert.equal(call.posts.length, 0);
});

test('a demo setup that succeeds after the peer fails is still finalized as interrupted', async () => {
    let answer;
    let setupRequested;
    const requested = new Promise(resolve => { setupRequested = resolve; });
    const call = interview({demo: true, connect: () => new Promise(resolve => {
        answer = resolve;
        setupRequested();
    })});
    const starting = call.start();
    await requested;
    call.peer.connectionState = 'failed';
    call.peer.connectionstatechange();
    assert.equal(call.media.stopped, true);
    assert.equal(call.posts.length, 0);
    answer({ok: true, json: async () => ({seconds_remaining: 120, sdp: 'answer'})});
    await starting;
    assert.deepEqual(call.posts, [{outcome: 'interrupted', transcript: undefined}]);
});

test('a reasonless server hangup just before the demo clock expires counts as normal completion', async () => {
    const call = interview({demo: true, connect: async () => ({
        ok: true, json: async () => ({seconds_remaining: 120, sdp: 'answer'}),
    })});
    await call.start();
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 0, end_ms: 300});
    call.event('session.input_transcript.delta', {delta: 'Thanks!', start_ms: 400, end_ms: 600});
    call.fire(250, 119300);
    call.channel.dispatchEvent({type: 'close'});
    await new Promise(setImmediate);
    assert.deepEqual(call.posts, [{outcome: 'complete', transcript: undefined}]);
});

test('reloading retries an unconfirmed demo finish without retaining any speech', async () => {
    const storage = new Map();
    const call = interview({demo: true, storage, upload: async () => ({ok: false, status: 503})});
    await call.start();
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 0, end_ms: 300});
    call.event('session.input_transcript.delta', {delta: 'Thanks!', start_ms: 400, end_ms: 600});
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.deepEqual([...storage.values()], ['complete']);

    const reloaded = interview({demo: true, storage});
    await new Promise(setImmediate);
    assert.deepEqual(reloaded.posts, [{outcome: 'complete', transcript: undefined}]);
    assert.equal(storage.size, 0);
});

test('ending after a greeting alone does not count as a completed demo', async () => {
    const call = interview({demo: true, speaker: 'Demo'});
    await call.start();
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 0, end_ms: 300});
    call.get('end-voice').click();
    call.event('session.closed', {reason: 'close_requested'});
    await new Promise(setImmediate);
    assert.deepEqual(call.posts, [{outcome: 'interrupted', transcript: undefined}]);
});

test('coach greeting retry, checkpoints and final submission retain the coaching guest role', async () => {
    const call = interview({speaker: 'Coach'});
    await call.start();
    call.event('session.started');
    call.fire(8000, 8000);
    assert.match(call.channel.sent[0].content, /greet the coach/i);
    call.event('session.output_transcript.delta', {delta: 'What surprised you at practice?', start_ms: 0, end_ms: 500});
    call.event('session.input_transcript.delta', {delta: 'Alex asked for another round.', start_ms: 700, end_ms: 1400});
    const turns = [['Interviewer', 'What surprised you at practice?'], ['Coach', 'Alex asked for another round.']];
    await new Promise(setImmediate);
    assert.deepEqual(call.checkpoints.at(-1).transcript, turns);
    call.get('end-voice').click();
    call.event('session.closed');
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, turns);
});

test('standalone answers are checkpointed and submitted under the guest speaker label', async () => {
    const call = interview({speaker: 'Guest'});
    await call.start();
    call.channel.open();
    assert.equal(call.get('end-voice').disabled, false);
    call.fire(8000, 8000);
    assert.equal(call.channel.sent.at(-1).event_id, 'hotdog-greeting-retry');
    call.event('session.input_transcript.delta', {delta: 'I opened the gym in May.', start_ms: 0, end_ms: 500});
    await new Promise(setImmediate);
    const turns = [['Guest', 'I opened the gym in May.']];
    assert.deepEqual(call.checkpoints.at(-1).transcript, turns);
    call.get('end-voice').click();
    call.channel.close();
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, turns);
});

test('standalone channel closure preserves interrupted answers and submits when the cutoff has elapsed', async () => {
    for (const [elapsed, shouldSubmit] of [[3000, false], [360100, true]]) {
        const call = interview({speaker: 'Guest'});
        await call.start();
        call.channel.open();
        call.event('session.input_transcript.delta', {delta: 'My first answer.', start_ms: 200, end_ms: 800});
        // The call can end on the server while the tab's countdown is suspended.
        call.fire(2000, elapsed);
        call.channel.close();
        await new Promise(setImmediate);
        assert.equal(call.posts.length, shouldSubmit ? 1 : 0);
        assert.deepEqual(JSON.parse(call.get('voice-transcript').value), [['Guest', 'My first answer.']]);
    }
});

test('a long guest interview can send its full transcript when leaving after ending the call', async () => {
    const call = interview({speaker: 'Guest'});
    await call.start();
    const text = '🎙'.repeat(18000) + ' My last answer.';
    call.event('session.input_transcript.delta', {delta: text, start_ms: 0, end_ms: 2000});
    call.get('end-voice').click();
    call.window.pagehide();
    await new Promise(setImmediate);
    assert.equal(call.posts[0].options.keepalive, false);
    assert.deepEqual(call.posts[0].transcript, [['Guest', text]]);
});

test('a failed upload survives a reload in this tab only for the original interview', async () => {
    const storage = new Map();
    const call = interview({storage, upload: () => { throw Error('Offline'); }});
    await call.start();
    call.event('session.input_transcript.delta', {delta: 'Our camp raised the money.', start_ms: 0, end_ms: 1200});
    call.event('session.closed', {reason: 'close_requested'});
    await new Promise(setImmediate);
    assert.equal(call.posts.length, 1);
    const other = interview({storage, nonce: 'second-call', recovery: true});
    assert.equal(other.posts.length, 0);
    assert.equal(other.get('voice-submission').hidden, true);
    const reloaded = interview({storage, recovery: true});
    await new Promise(setImmediate);
    assert.deepEqual(reloaded.posts.map(p => p.transcript), [[['Promoter', 'Our camp raised the money.']]]);
    assert.equal(storage.size, 0);
});

test('manual recovery waits for an explicit submit and a receipt clears only its own saved answers', async () => {
    const storage = new Map();
    const auto = false;
    for (const nonce of ['morgan', 'casey']) {
        const call = interview({auto, nonce, storage});
        await call.start();
        call.event('session.input_transcript.delta', {delta: nonce + ' spoke.', start_ms: 20, end_ms: 260});
        call.window.pagehide();
        assert.equal(call.posts.length, 0);
    }
    interview({nonce: 'casey', storage, receipt: true});
    assert.equal(storage.size, 1);
    const reloaded = interview({auto, nonce: 'morgan', storage, recovery: true});
    assert.equal(reloaded.get('voice-submission').hidden, false);
    reloaded.window.online();
    assert.equal(reloaded.posts.length, 0);
    reloaded.get('voice-submission').submit({preventDefault() {}});
    await new Promise(setImmediate);
    assert.deepEqual(reloaded.posts[0].transcript, [['Promoter', 'morgan spoke.']]);
    assert.equal(storage.size, 0);
});

test('a ten-minute promoter call starts wrapping up a minute before the limit and stays open for the final answer', async () => {
    const call = interview({connect: async () => ({ok: true, json: async () => ({seconds_remaining: 600, sdp: 'answer'})})});
    await call.start();
    call.event('session.started');
    call.fire(250, 420000);
    call.fire(250, 539000);
    assert.deepEqual(call.channel.sent, []);
    assert.equal(call.media.stopped, false);
    call.fire(250, 540000);
    assert.match(call.channel.sent[0].content, /Let the guest finish.*one short final question/);
    assert.match(call.get('voice-time').textContent, /^Wrapping up/);
    assert.equal(call.media.stopped, false);
    call.fire(250, 588000);
    call.fire(250, 599000);
    assert.deepEqual(call.channel.sent.map(message => message.type), ['session.instructions.append', 'session.instructions.append']);
    assert.match(call.channel.sent[1].content, /brief thank-you.*Ask no more questions/);
    assert.equal(call.media.stopped, false);
    call.fire(250, 600000);
    assert.deepEqual(call.channel.sent.map(message => message.type), [
        'session.instructions.append', 'session.instructions.append', 'session.close',
    ]);
    assert.ok(call.media.stopped);
});

test('standalone calls and demos get a wrap window scaled to their duration', async () => {
    for (const [minutes, wrapSeconds, demo] of [[1, 18, false], [2, 36, true], [120, 60, false]]) {
        const duration = minutes * 60;
        const call = interview({demo, speaker: demo ? 'Demo' : 'Guest', connect: async () => ({
            ok: true, json: async () => ({seconds_remaining: duration, sdp: 'answer'}),
        })});
        await call.start();
        if (demo) call.event('session.started');
        else call.channel.open();
        call.fire(250, (duration - wrapSeconds - 1) * 1000);
        assert.deepEqual(call.channel.sent, []);
        call.fire(250, (duration - wrapSeconds) * 1000);
        assert.equal(call.channel.sent[0].type, 'session.instructions.append');
        assert.ok(call.channel.sent[0].content.includes(`${wrapSeconds} seconds left`));
        call.fire(250, duration * 1000);
        assert.deepEqual(call.channel.sent.map(message => message.type), ['session.instructions.append', 'session.close']);
        assert.ok(call.media.stopped);
    }
});

test('a six-minute promoter call captures dialogue during the wrap and submits once', async () => {
    const call = interview();
    await call.start();
    assert.equal(call.peer.answer.sdp, 'answer');
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Which bout?', start_ms: 1, end_ms: 950});
    call.event('session.input_transcript.delta'); // Ignore an empty update and keep the valid turns.
    call.fire(250, 316000);
    call.fire(250, 317000);
    call.event('session.input_transcript.delta', {delta: 'The opener.', start_ms: 2300, end_ms: 3400});
    call.fire(250, 360000);
    assert.deepEqual(call.channel.sent.map(message => message.type), ['session.instructions.append', 'session.close']);
    assert.ok(call.media.stopped);
    call.event('session.closed');
    call.channel.close();
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, [['Interviewer', 'Which bout?'], ['Promoter', 'The opener.']]);
    assert.equal(call.window.location.assigned, 'https://example.test/interview/thanks');
    call.window.pagehide();
    assert.equal(call.posts.length, 1);
});

test('leaving mid-call keeps answers private even with automatic submission enabled', async () => {
    for (const auto of [false, true]) {
        const call = interview({auto});
        await call.start();
        call.event('session.input_transcript.delta', {delta: 'Both gyms helped.', start_ms: 0, end_ms: 1000});
        call.window.pagehide();
        await new Promise(setImmediate);
        assert.equal(call.posts.length, 0);
        assert.deepEqual(call.checkpoints.at(-1).transcript, [['Promoter', 'Both gyms helped.']]);
        assert.equal(call.window.location.assigned, undefined);
        assert.ok(call.media.stopped);
    }
});

test('a discarded tab recovers every captured fragment and requires explicit final submission', async () => {
    const storage = new Map();
    const live = interview({storage});
    await live.start();
    live.event('session.output_transcript.delta', {delta: 'Why this card?', start_ms: 0, end_ms: 850});
    live.event('session.input_transcript.delta', {delta: 'For the', start_ms: 1100, end_ms: 1500});
    live.event('session.input_transcript.delta', {delta: ' local fighters.', start_ms: 1500, end_ms: 2200});
    const reload = interview({storage, recovery: true}); // OS discards the page without firing pagehide.
    reload.window.online();
    assert.equal(reload.posts.length, 0);
    assert.equal(reload.get('voice-submission').hidden, false);
    assert.match(reload.get('voice-status').textContent, /interrupt/i);
    assert.equal(reload.get('captured-answers').hidden, false);
    assert.equal(reload.get('captured-turns').textContent, 'Interviewer: Why this card?\n\nPromoter: For the local fighters.');
    assert.equal(Number(reload.get('voice-submission').elements.sequence.value), 3);
    reload.get('voice-submission').submit({preventDefault() {}});
    await new Promise(setImmediate);
    assert.deepEqual(reload.posts[0].transcript, [['Interviewer', 'Why this card?'], ['Promoter', 'For the local fighters.']]);
    assert.equal(storage.size, 0);
});

test('backgrounding on a phone flushes new answers privately while leaving the call running', async () => {
    const call = interview();
    await call.start();
    call.event('session.input_transcript.delta', {delta: 'Camp', start_ms: 0, end_ms: 150});
    await new Promise(setImmediate);
    call.event('session.input_transcript.delta', {delta: ' starts tomorrow.', start_ms: 150, end_ms: 800});
    call.document.visibilityState = 'hidden';
    call.document.dispatchEvent({type: 'visibilitychange'});
    await new Promise(setImmediate);
    assert.deepEqual(call.checkpoints.at(-1), {sequence: 2, transcript: [['Promoter', 'Camp starts tomorrow.']]});
    assert.equal(call.posts.length, 0);
    assert.equal(call.media.stopped, false);
});

test('server recovery and literal transcript review still work when tab storage is denied', async () => {
    const storage = {get() { throw Error('Storage denied'); }, set() { throw Error('Storage denied'); },
        delete() { throw Error('Storage denied'); }};
    const call = interview({storage});
    const words = 'My gym calls me <Flash>.';
    await call.start();
    call.event('session.input_transcript.delta', {delta: words, start_ms: 0, end_ms: 100});
    const reload = interview({storage, serverCheckpoint: call.checkpoints[0], recovery: true});
    assert.equal(reload.get('captured-turns').textContent, 'Promoter: ' + words);
    assert.equal(reload.get('captured-turns').innerHTML, undefined);
    assert.equal(reload.posts.length, 0);
    reload.get('voice-submission').submit({preventDefault() {}});
    await new Promise(setImmediate);
    assert.deepEqual(reload.posts[0].transcript, [['Promoter', words]]);
});

test('server checkpoints coalesce and recover in the same authorized browser without tab storage', async () => {
    let resolve;
    const live = interview({checkpoint: () => new Promise(r => { resolve = r; })});
    await live.start();
    live.event('session.input_transcript.delta', {delta: 'One', start_ms: 0, end_ms: 200});
    live.event('session.input_transcript.delta', {delta: ' two', start_ms: 200, end_ms: 400});
    live.event('session.input_transcript.delta', {delta: ' three', start_ms: 400, end_ms: 600});
    assert.equal(live.checkpoints.length, 1);
    resolve({ok: true, status: 204});
    await new Promise(setImmediate);
    live.fire(5000, 5000);
    assert.deepEqual(live.checkpoints.map(c => c.sequence), [1, 3]);
    const reload = interview({serverCheckpoint: live.checkpoints.at(-1), recovery: true});
    reload.window.online();
    assert.equal(reload.posts.length, 0);
    assert.equal(reload.get('voice-submission').hidden, false);
    assert.deepEqual(JSON.parse(reload.get('voice-transcript').value), [['Promoter', 'One two three']]);
});

test('an unexpected disconnect, safety stop, or unknown close never triggers automatic publication', async () => {
    for (const reason of ['peer', 'channel', 'connection_lost', 'content', 'remote_hangup', 'unknown']) {
        const call = interview();
        await call.start();
        call.event('session.input_transcript.delta', {delta: 'This was my first answer.', start_ms: 0, end_ms: 850});
        if (reason === 'peer') {
            call.peer.connectionState = 'failed';
            call.peer.connectionstatechange();
        } else if (reason === 'channel') call.channel.close();
        else call.event('session.closed', {reason});
        call.window.online();
        assert.equal(call.posts.length, 0, reason);
        assert.match(call.get('voice-status').textContent, /interrupted/, reason);
        assert.equal(call.get('voice-submission').hidden, false, reason);
    }
    const expired = interview();
    await expired.start();
    expired.event('session.input_transcript.delta', {delta: 'My final answer.', start_ms: 0, end_ms: 850});
    expired.event('session.closed', {reason: 'expired'});
    assert.equal(expired.posts.length, 1);
    assert.equal(expired.posts[0].options.keepalive, false);
});

test('a newer server checkpoint wins over an older pending final in the current tab', async () => {
    const storage = new Map();
    const older = interview({storage, upload: () => { throw Error('offline'); }});
    await older.start();
    older.event('session.input_transcript.delta', {delta: 'Earlier.', start_ms: 0, end_ms: 160});
    older.event('session.closed', {reason: 'close_requested'});
    await new Promise(setImmediate);
    const transcript = [['Promoter', 'Earlier. More answers.']];
    const reload = interview({storage, recovery: true, serverCheckpoint: {sequence: 5, transcript}});
    reload.window.online();
    assert.equal(reload.posts.length, 0);
    assert.deepEqual(JSON.parse(reload.get('voice-transcript').value), transcript);
    assert.equal(Number(reload.get('voice-submission').elements.sequence.value), 5);
});

test('a failed private checkpoint is retried with all turns and a failed final leaves its receipt pending', async () => {
    const storage = new Map();
    let attempts = 0;
    const call = interview({storage, checkpoint: async () => ({ok: true, status: ++attempts > 1 ? 204 : 200}),
        upload: async () => ({status: 409})});
    await call.start();
    for (let i = 0; i < 75; i++)
        call.event('session.input_transcript.delta', {delta: 'x', start_ms: i * 50, end_ms: (i + 1) * 50});
    await new Promise(setImmediate);
    call.fire(5000, 5000);
    assert.deepEqual(call.checkpoints.at(-1), {sequence: 75, transcript: [['Promoter', 'x'.repeat(75)]]});
    call.get('end-voice').click();
    call.event('session.closed', {reason: 'close_requested'});
    await new Promise(setImmediate);
    assert.match(call.get('voice-status').textContent, /reload/i);
    assert.equal(call.window.location.assigned, undefined);
    const different = [['Promoter', 'An earlier tab captured different words.']];
    const recovered = interview({storage, recovery: true, serverCheckpoint: {sequence: 75, transcript: different}});
    assert.equal(recovered.posts.length, 0);
    assert.deepEqual(JSON.parse(recovered.get('voice-transcript').value), different);
    recovered.get('voice-submission').submit({preventDefault() {}});
    await new Promise(setImmediate);
    assert.equal(storage.size, 0);
});

test('a successful HTML response cannot acknowledge a private checkpoint', async () => {
    let attempts = 0;
    const call = interview({checkpoint: async () => ({ok: true, status: ++attempts === 1 ? 200 : 204})});
    await call.start();
    call.event('session.input_transcript.delta', {delta: 'My answer.', start_ms: 0, end_ms: 850});
    await new Promise(setImmediate);
    call.fire(5000, 5000);
    assert.deepEqual(call.checkpoints.map(c => c.sequence), [1, 1]);
});

test('unplugging a microphone lets the guest resume on the same call and original clock', async () => {
    let handshakes = 0;
    const nextTrack = {...element(), readyState: 'live', stop() { this.readyState = 'ended'; }};
    const call = interview({
        connect: async () => {
            handshakes++;
            return {ok: true, json: async () => ({seconds_remaining: 360, sdp: 'same-call'})};
        },
        acquireReplacement: async () => ({getAudioTracks: () => [nextTrack], getTracks: () => [nextTrack]})
    });
    await call.start();
    call.event('session.started');
    call.event('session.input_transcript.delta', {delta: 'Before unplugging.', start_ms: 0, end_ms: 1000});
    call.media.muted = true;
    call.media.dispatchEvent({type: 'mute'});
    assert.equal(call.get('mic-recovery').hidden, false);
    call.media.muted = false;
    call.media.dispatchEvent({type: 'unmute'});
    assert.equal(call.get('mic-recovery').hidden, true);
    call.media.readyState = 'ended';
    call.media.dispatchEvent({type: 'ended'});
    assert.equal(call.get('mic-recovery').hidden, false);
    await call.get('reconnect-mic').click();
    assert.equal(call.sender.track, nextTrack);
    assert.ok(call.media.stopped);
    assert.equal(handshakes, 1);
    assert.equal(call.get('mic-recovery').hidden, true);
    call.event('session.input_transcript.delta', {delta: 'After reconnecting.', start_ms: 6000, end_ms: 6800});
    call.fire(250, 360000);
    assert.deepEqual(call.channel.sent.map(e => e.type), ['session.close']);
    assert.equal(nextTrack.readyState, 'ended');
    call.event('session.closed');
    assert.deepEqual(call.posts[0].transcript, [['Promoter', 'Before unplugging.'], ['Promoter', 'After reconnecting.']]);
});

test('ending or leaving while microphone permission is pending releases the late stream', async () => {
    for (const leavePage of [false, true]) {
        let allowMic;
        const call = interview({acquireReplacement: () => new Promise(resolve => { allowMic = resolve; })});
        await call.start();
        call.event('session.started');
        call.media.readyState = 'ended';
        call.media.dispatchEvent({type: 'ended'});
        const recovery = call.get('reconnect-mic').click();
        if (leavePage) call.window.dispatchEvent({type: 'pagehide'});
        else call.get('end-voice').click();
        const nextTrack = {stopped: false, stop() { this.stopped = true; }};
        allowMic({getAudioTracks: () => [nextTrack], getTracks: () => [nextTrack]});
        await recovery;
        assert.ok(nextTrack.stopped);
        assert.equal(call.sender.track, call.media);
        assert.equal(call.get('mic-recovery').hidden, true);
    }
});

test('losing the microphone before negotiation leaves the invite available without requesting a session', async () => {
    let handshakes = 0;
    const call = interview({connect: () => { handshakes++; }});
    call.peer.createOffer = async () => {
        call.media.readyState = 'ended';
        call.media.dispatchEvent({type: 'ended'});
        return {sdp: 'v=0'};
    };
    await call.start();
    assert.equal(handshakes, 0);
    assert.equal(call.get('start-voice').disabled, false);
    assert.match(call.get('voice-status').textContent, /connect a microphone/i);
    assert.equal(call.get('mic-recovery').hidden, true);
});

test('a stalled session handshake releases the microphone and stops the connection', async () => {
    const call = interview({connect: ({signal}) => new Promise((_, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason));
    })});
    const connecting = call.start();
    await new Promise(setImmediate);
    call.fire(35000, 35000);
    await connecting;
    assert.ok(call.media.stopped);
    assert.ok(call.peer.closed);
    assert.match(call.get('voice-status').textContent, /timed out/);
    assert.equal(call.posts.length, 0);
});

test('a silent connection requests one greeting, reports the delay, and recognizes the first reply', async () => {
    const call = interview();
    await call.start();
    call.event('session.started');
    call.fire(8000, 8000);
    assert.match(call.get('voice-status').textContent, /microphone is on/);
    assert.deepEqual(call.channel.sent.map(message => message.type), ['session.instructions.append']);
    assert.match(call.channel.sent[0].content, /promoter/);
    call.fire(10000, 18000);
    assert.match(call.get('voice-status').textContent, /has not responded/);
    call.event('session.output_transcript.delta', {delta: 'Welcome!', start_ms: 19000, end_ms: 19900});
    assert.match(call.get('voice-status').textContent, /Hotdog responded/);
    call.event('session.closed');
    assert.equal(call.posts.length, 0);
});
