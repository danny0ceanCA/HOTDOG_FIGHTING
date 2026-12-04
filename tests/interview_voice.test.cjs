const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const script = fs.readFileSync(require.resolve('../static/interview_voice.js'), 'utf8');

function element() {
    return {dataset: {}, addEventListener(type, handler) { this[type] = handler; }};
}

function interview({auto = true, connect} = {}) {
    const elements = new Map();
    const document = {getElementById(id) {
        if (!elements.has(id)) elements.set(id, element());
        return elements.get(id);
    }};
    const get = id => document.getElementById(id);
    const window = element();
    const panel = get('voice-interview');
    panel.dataset = {speaker: 'Promoter', connect: '/interview/voice-session'};
    const form = get('voice-submission');
    form.elements = {csrf: {value: 'test'}};
    form.action = '/interview';
    form.querySelector = () => get('submit');
    if (auto) form.dataset.thanks = '/interview/thanks';
    const channel = {...element(), readyState: 'open', sent: [], close() { this.readyState = 'closed'; },
        send(message) { this.sent.push(JSON.parse(message)); }};
    const media = {stopped: false, stop() { this.stopped = true; }};
    const stream = {getAudioTracks: () => [media], getTracks: () => [media]};
    const peer = {...element(), iceGatheringState: 'complete', createDataChannel: () => channel,
        createOffer: async () => ({sdp: 'v=0'}), async setLocalDescription(offer) { this.localDescription = offer; },
        async setRemoteDescription(answer) { this.answer = answer; }, getStats: async () => new Map(),
        addTrack() {}, close() { this.closed = true; }};
    window.RTCPeerConnection = function () { return peer; };
    const timers = new Map();
    let timerId = 0, now = 0;
    const timer = (handler, delay) => { timers.set(++timerId, {handler, delay}); return timerId; };
    const posts = [];
    const fetch = async (url, options) => {
        if (url === panel.dataset.connect) {
            if (connect) return connect(options);
            return {ok: true, json: async () => ({seconds_remaining: 360, sdp: 'answer'})};
        }
        posts.push({options, transcript: JSON.parse(get('voice-transcript').value)});
        return {ok: true, redirected: true, url: 'https://example.test/interview/thanks'};
    };
    window.location = {assign(url) { this.assigned = url; }};
    vm.runInNewContext(script, {document, window, URL, navigator: {mediaDevices: {getUserMedia: async () => stream}},
        RTCPeerConnection: window.RTCPeerConnection, fetch, AbortController,
        FormData: class { set() {} }, performance: {now: () => now}, setTimeout: timer, setInterval: timer,
        clearTimeout: id => timers.delete(id), clearInterval: id => timers.delete(id)});
    return {get, peer, window, media, channel, posts, start: () => get('start-voice').click(),
        event: (type, details = {}) => channel.message({data: JSON.stringify({type, ...details})}),
        fire(delay, elapsed) {
            now = elapsed;
            const scheduled = [...timers.values()].find(t => t.delay === delay);
            assert.ok(scheduled, 'a timer is scheduled for ' + delay);
            scheduled.handler();
        }};
}

test('a six-minute promoter call cues the wrap once, captures both speakers and submits once', async () => {
    const call = interview();
    await call.start();
    assert.equal(call.peer.answer.sdp, 'answer');
    call.event('session.started');
    call.event('session.output_transcript.delta', {delta: 'Which bout?', start_ms: 1, end_ms: 950});
    call.event('session.input_transcript.delta'); // Ignore an empty update and keep the valid turns.
    call.event('session.input_transcript.delta', {delta: 'The opener.', start_ms: 2300, end_ms: 3400});
    call.fire(250, 316000);
    call.fire(250, 317000);
    call.fire(250, 360000);
    assert.deepEqual(call.channel.sent.map(message => message.type), ['session.thinking.append', 'session.close']);
    assert.ok(call.media.stopped);
    call.event('session.closed');
    call.channel.close();
    await new Promise(setImmediate);
    assert.deepEqual(call.posts[0].transcript, [['Interviewer', 'Which bout?'], ['Promoter', 'The opener.']]);
    assert.equal(call.window.location.assigned, 'https://example.test/interview/thanks');
    call.window.pagehide();
    assert.equal(call.posts.length, 1);
});

test('leaving with answers submits captured turns only when automatic submission was enabled', async () => {
    for (const auto of [false, true]) {
        const call = interview({auto});
        await call.start();
        call.event('session.input_transcript.delta', {delta: 'Both gyms helped.', start_ms: 0, end_ms: 1000});
        call.window.pagehide();
        await new Promise(setImmediate);
        assert.equal(call.posts.length, auto ? 1 : 0);
        if (auto) {
            assert.ok(call.posts[0].options.keepalive);
            assert.deepEqual(call.posts[0].transcript, [['Promoter', 'Both gyms helped.']]);
            assert.equal(call.window.location.assigned, undefined);
        }
        assert.ok(call.media.stopped);
    }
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
