const panel = document.getElementById('voice-interview');
const guestSpeaker = ['Coach', 'Promoter'].includes(panel?.dataset.speaker) ? panel.dataset.speaker : 'Fighter';
const start = document.getElementById('start-voice');
const end = document.getElementById('end-voice');
const audio = document.getElementById('interviewer-audio');
const status = document.getElementById('voice-status');
const time = document.getElementById('voice-time');
const submission = document.getElementById('voice-submission');
const transcriptField = document.getElementById('voice-transcript');
const diagnostics = document.getElementById('voice-diagnostics');
const diagnosticLog = document.getElementById('voice-log');
const mediaStats = document.getElementById('voice-media-stats');
const playbackButton = document.getElementById('voice-direct');
const entries = [];
const fragments = [];
let peer;
let channel;
let microphone;
let playbackContext;
let remoteTrack;
let boosted = false;
let speechReceived = false;
let reportedSilence = false;
let modelReady = false;
let wrapCueSent = false;
let greetingTimer;
let replyTimer;
let sessionTimer;
let deadline;
let clock;
let mediaClock;
let forceClose;
let closing = false;
let finished = false;
let sendingTranscript = false;
let transcriptDelivered = false;
const receipt = document.getElementById('interview-receipt');
const receiptKey = submission?.dataset.receiptKey || receipt?.dataset.receiptKey;
const pendingKey = receiptKey && 'hotdog.pending-interview.' + receiptKey;
const providerBrand = /open[\s._-]*ai|gpt/i;

function clearPendingTranscript() {
    if (!pendingKey) return;
    try { window.sessionStorage.removeItem(pendingKey); } catch { /* Browser storage can be disabled. */ }
}

function restoreTranscript() {
    if (!pendingKey) return;
    let pending;
    try { pending = window.sessionStorage.getItem(pendingKey); } catch { return; }
    if (!pending) return;
    transcriptField.value = pending;
    submission.hidden = false;
    status.textContent = 'This tab recovered your unsent interview.';
    if (submission.dataset.thanks) void sendTranscript();
}

function log(message, show = false) {
    entries.push(`${new Date().toLocaleTimeString()}  ${message}`);
    if (entries.length > 40) entries.shift();
    diagnosticLog.textContent = entries.join('\n');
    diagnosticLog.scrollTop = diagnosticLog.scrollHeight;
    if (show) diagnostics.open = true;
}

function safeCode(value) {
    return typeof value === 'string' && /^[\w.\[\]-]{1,80}$/.test(value) && !providerBrand.test(value) ? value : '';
}

function noteResponse() {
    speechReceived = true;
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    if (reportedSilence) {
        reportedSilence = false;
        status.textContent = 'Hotdog responded. Press play on the audio control if you still can’t hear him.';
    }
}

function stopConnection() {
    clearInterval(clock);
    clearInterval(mediaClock);
    clearTimeout(forceClose);
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    clearTimeout(sessionTimer);
    microphone?.getTracks().forEach(track => track.stop());
    channel?.close();
    peer?.close();
    audio.srcObject = null;
    playbackContext?.close().catch(() => {});
    playbackContext = null;
    audio.hidden = true;
    playbackButton.disabled = true;
    time.textContent = '';
    end.disabled = true;
}

function interviewerStream(track) {
    const stream = new MediaStream([track]);
    if (playbackContext?.state !== 'running') return stream;

    const voice = playbackContext.createMediaStreamSource(stream);
    const boost = playbackContext.createGain();
    const compressor = playbackContext.createDynamicsCompressor();
    const output = playbackContext.createMediaStreamDestination();
    boost.gain.value = 1.45;
    compressor.threshold.value = -4;
    compressor.knee.value = 3;
    compressor.ratio.value = 16;
    compressor.attack.value = 0.003;
    voice.connect(boost).connect(compressor).connect(output);
    return output.stream;
}

function playRemote() {
    audio.srcObject = boosted ? interviewerStream(remoteTrack) : new MediaStream([remoteTrack]);
    audio.hidden = false;
    log(boosted ? 'Using boosted playback.' : 'Using direct playback.');
    audio.play().catch(error => {
        log(`Playback blocked (${safeCode(error.name) || 'unknown error'}). Press play on the audio control.`, true);
        status.textContent = 'Press play on the audio control to hear Hotdog.';
    });
}

async function reportMedia(connection) {
    try {
        let packets = 0;
        let incomingEnergy;
        let micEnergy;
        for (const stat of (await connection.getStats()).values()) {
            if ((stat.kind || stat.mediaType) !== 'audio') continue;
            if (stat.type === 'inbound-rtp') {
                packets += stat.packetsReceived || 0;
                incomingEnergy = stat.totalAudioEnergy;
            } else if (stat.type === 'media-source') {
                micEnergy = stat.totalAudioEnergy;
            }
        }
        if (finished) return;
        const energy = value => value == null ? 'unknown' : value > 0 ? 'detected' : 'none yet';
        mediaStats.textContent = `Incoming audio packets: ${packets} · Hotdog audio: ${energy(incomingEnergy)} · Microphone signal: ${energy(micEnergy)}`;
        if (incomingEnergy > 0 && !speechReceived) {
            noteResponse();
            log('First incoming audio signal detected.');
        }
    } catch {
        if (!finished) mediaStats.textContent = 'Media statistics are unavailable in this browser.';
    }
}

function finish(leavingPage = false) {
    if (finished) return;
    finished = true;
    stopConnection();
    const turns = [];
    let previousEnd = 0;
    for (const fragment of fragments.sort((a, b) => a.start - b.start)) {
        const previous = turns.at(-1);
        if (previous && previous[0] === fragment.speaker && fragment.start - previousEnd < 1400) {
            previous[1] += fragment.text;
        } else {
            turns.push([fragment.speaker, fragment.text]);
        }
        previousEnd = fragment.end;
    }
    const transcript = turns.filter(([, text]) => text.trim());
    if (!transcript.some(([speaker]) => speaker === guestSpeaker)) {
        status.textContent = 'The interview ended before any of your answers were transcribed.';
        return;
    }
    transcriptField.value = JSON.stringify(transcript);
    if (pendingKey) {
        try { window.sessionStorage.setItem(pendingKey, transcriptField.value); } catch { /* Keep the form usable. */ }
    }
    status.textContent = 'Voice interview ended.';
    submission.hidden = false;
    if (submission.dataset.thanks) void sendTranscript(leavingPage);
}

async function sendTranscript(leavingPage = false) {
    if (sendingTranscript || transcriptDelivered || !transcriptField.value) return;
    sendingTranscript = true;
    const button = submission.querySelector('button[type="submit"]');
    button.disabled = true;
    status.textContent = 'Sending the interview transcript…';
    const upload = new AbortController();
    const timer = setTimeout(() => upload.abort(), 20000);
    try {
        const response = await fetch(submission.action, {
            method: 'POST', body: new FormData(submission), keepalive: true, signal: upload.signal
        });
        const receiptUrl = submission.dataset.receiptUrl || submission.dataset.thanks;
        if (response.ok && response.redirected && new URL(response.url).pathname === receiptUrl) {
            transcriptDelivered = true;
            clearPendingTranscript();
            if (leavingPage) status.textContent = 'Interview transcript sent.';
            else window.location.assign(response.url);
            return;
        }
    } catch {
        // The transcript remains in the form for a manual retry.
    } finally {
        clearTimeout(timer);
        sendingTranscript = false;
    }
    status.textContent = 'Your transcript has not been confirmed. Keep this tab open and use Submit interview to try again.';
    button.disabled = false;
}

if (submission?.dataset.receiptUrl) {
    submission.addEventListener('submit', event => {
        event.preventDefault();
        void sendTranscript();
    });
    window.addEventListener('online', () => {
        if (submission.dataset.thanks && transcriptField.value) void sendTranscript();
    });
    restoreTranscript();
} else if (receipt?.dataset.receiptKey) {
    clearPendingTranscript();
}

function endInterview() {
    if (closing || finished) return;
    closing = true;
    end.disabled = true;
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    log('Ending the interview.');
    microphone?.getTracks().forEach(track => track.stop());
    status.textContent = 'Finishing the transcript…';
    if (channel?.readyState !== 'open') {
        finish();
        return;
    }
    forceClose = setTimeout(finish, 4000);
    channel.send(JSON.stringify({ type: 'session.close' }));
}

function updateInterviewClock() {
    const seconds = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    time.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} remaining`;
    if (seconds === 0) {
        endInterview();
        return;
    }
    if (seconds > 45 || wrapCueSent || closing || finished || !modelReady || channel?.readyState !== 'open') return;
    channel.send(JSON.stringify({ type: 'session.thinking.append', event_id: 'hotdog-wrap-cue', delegation_id: null,
        content: `The interview has about ${seconds} seconds left before the scheduled cutoff.` }));
    wrapCueSent = true;
    log('Closing cue sent to Hotdog.');
}

function waitForIce(connection) {
    if (connection.iceGatheringState === 'complete') return Promise.resolve();
    return new Promise((resolve, reject) => {
        const controller = new AbortController();
        const timeout = setTimeout(() => {
            controller.abort();
            reject(new Error('The browser could not prepare the voice connection.'));
        }, 10000);
        connection.addEventListener('icegatheringstatechange', () => {
            if (connection.iceGatheringState !== 'complete') return;
            clearTimeout(timeout);
            controller.abort();
            resolve();
        }, { signal: controller.signal });
    });
}

start?.addEventListener('click', async () => {
    start.disabled = true;
    finished = false;
    let attempted = false;
    let stage = 'microphone';
    log('Requesting microphone access.');
    status.textContent = 'Waiting for microphone access…';
    try {
        if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) {
            throw new Error('Open the interview in a browser that supports microphone access.');
        }
        microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (finished) {
            microphone.getTracks().forEach(track => track.stop());
            return;
        }
        log('Microphone access granted.');
        stage = 'WebRTC setup';
        peer = new RTCPeerConnection();
        peer.addEventListener('connectionstatechange', () => {
            if (finished) return;
            log(`WebRTC connection: ${peer.connectionState}.`, peer.connectionState === 'failed');
            if (peer.connectionState === 'failed') {
                finish();
                if (!speechReceived) status.textContent = 'The browser could not establish the voice connection.';
            }
        });
        peer.addEventListener('track', ({ track }) => {
            remoteTrack = track;
            playbackButton.disabled = false;
            log('Hotdog’s audio track arrived.');
            playRemote();
        });
        microphone.getAudioTracks().forEach(track => peer.addTrack(track, microphone));
        channel = peer.createDataChannel('oai-events');
        channel.addEventListener('open', () => log('Interview event channel opened.'));
        channel.addEventListener('message', ({ data }) => {
            let event;
            try { event = JSON.parse(data); } catch { return; }
            if (!event || typeof event.type !== 'string') return;
            if (event.type === 'session.started') {
                modelReady = true;
                clearTimeout(sessionTimer);
                log('Voice session started. Waiting for Hotdog’s greeting.');
                status.textContent = 'Connected. Speak naturally with the AI interviewer.';
                end.disabled = false;
                greetingTimer = setTimeout(() => {
                    if (closing || finished || speechReceived || channel.readyState !== 'open') return;
                    log('No greeting detected after 8 seconds. Asking Hotdog to speak once.', true);
                    reportedSilence = true;
                    status.textContent = 'Waiting for Hotdog. Check that your microphone is on and say “Hey, Hotdog.”';
                    channel.send(JSON.stringify({ type: 'session.instructions.append', event_id: 'hotdog-greeting-retry',
                        delegation_id: null,
                        content: `Greet the ${guestSpeaker.toLowerCase()} aloud now as Hotdog from Hotdog Fighting, and ask the first question.` }));
                    replyTimer = setTimeout(() => {
                        if (closing || finished || speechReceived) return;
                        status.textContent = 'Hotdog has not responded. Open Troubleshoot audio to check your microphone and speakers, or end the interview.';
                        log('No Hotdog audio or transcript arrived after the greeting retry.', true);
                    }, 10000);
                }, 8000);
            } else if (event.type === 'session.closed') {
                log(`Voice session ended (${safeCode(event.reason) || 'reason unavailable'}).`);
                finish();
            } else if (event.type === 'error') {
                log(`Voice session error (${safeCode(event.error?.code) || 'code unavailable'}).`, true);
            } else if (event.type === 'session.input_transcript.delta' || event.type === 'session.output_transcript.delta') {
                if (typeof event.delta !== 'string' || !event.delta) return;
                const speaker = event.type === 'session.input_transcript.delta' ? guestSpeaker : 'Interviewer';
                if (!fragments.some(fragment => fragment.speaker === speaker)) {
                    log(`First ${speaker === guestSpeaker ? 'microphone' : 'Hotdog'} transcript received.`);
                }
                if (speaker === 'Interviewer' && !speechReceived) noteResponse();
                fragments.push({ speaker, text: event.delta, start: event.start_ms, end: event.end_ms });
            }
        });
        channel.addEventListener('close', () => {
            if (!finished) log('Interview event channel disconnected.', !closing);
            finish();
        });
        status.textContent = 'Connecting to the AI interviewer…';
        await peer.setLocalDescription(await peer.createOffer());
        await waitForIce(peer);
        if (finished) return;
        log('Browser prepared its voice connection.');
        const form = new FormData();
        form.set('csrf', submission.elements.csrf.value);
        form.set('sdp', peer.localDescription.sdp);
        attempted = true;
        stage = 'voice session setup';
        const setup = new AbortController();
        const timeout = setTimeout(() => setup.abort(), 35000);
        let response, result;
        try {
            response = await fetch(panel.dataset.connect, { method: 'POST', body: form, signal: setup.signal });
            result = await response.json();
        } catch (error) {
            if (setup.signal.aborted) throw new Error('Voice setup timed out. The microphone has been disconnected.');
            if (!response) throw error;
            result = {};
        } finally {
            clearTimeout(timeout);
        }
        if (finished) return;
        if (!response.ok) {
            const message = typeof result?.error === 'string' && result.error && !providerBrand.test(result.error)
                ? result.error : `The interview service returned HTTP ${response.status}.`;
            throw new Error(message);
        }
        log('Voice session request accepted.');
        stage = 'WebRTC negotiation';
        deadline = performance.now() + result.seconds_remaining * 1000;
        clock = setInterval(updateInterviewClock, 250);
        sessionTimer = setTimeout(() => {
            if (modelReady || finished) return;
            log('The browser is still waiting for the voice session to start.', true);
            status.textContent = 'The voice connection did not finish starting.';
            end.disabled = false;
        }, 15000);
        await peer.setRemoteDescription({ type: 'answer', sdp: result.sdp });
        if (finished) return;
        void reportMedia(peer);
        mediaClock = setInterval(() => void reportMedia(peer), 2000);
    } catch (error) {
        finished = true;
        stopConnection();
        const message = error.name === 'NotAllowedError' ? 'Microphone access was declined.'
            : stage === 'voice session setup' && error.name === 'Error' ? error.message
                : `Could not complete ${stage} (${safeCode(error.name) || 'unknown error'}).`;
        log(message, true);
        status.textContent = message;
        start.disabled = attempted;
    }
});

end?.addEventListener('click', endInterview);
audio?.addEventListener('playing', () => log('The audio player started.'));
audio?.addEventListener('error', () => log(`The audio player reported a problem (media error ${audio.error?.code || 'unknown'}).`, true));
playbackButton?.addEventListener('click', async () => {
    try {
        if (!boosted) {
            playbackContext ??= new window.AudioContext();
            await playbackContext.resume();
        }
        if (finished) return;
        boosted = !boosted;
        playbackButton.textContent = boosted ? 'Use direct playback' : 'Use boosted playback';
        playRemote();
    } catch {
        log('Boosted playback is unavailable. Direct playback remains active.', true);
    }
});
document.getElementById('voice-test-tone')?.addEventListener('click', async () => {
    let testContext;
    try {
        testContext = new window.AudioContext();
        await testContext.resume();
        const tone = testContext.createOscillator();
        const volume = testContext.createGain();
        tone.frequency.value = 520;
        const now = testContext.currentTime;
        volume.gain.setValueAtTime(0, now);
        volume.gain.linearRampToValueAtTime(0.12, now + 0.05);
        volume.gain.linearRampToValueAtTime(0, now + 0.3);
        tone.connect(volume).connect(testContext.destination);
        tone.addEventListener('ended', () => { void testContext.close(); }, { once: true });
        tone.start(now);
        tone.stop(now + 0.31);
        log('Played a short local test tone. If it was silent, check the browser or system audio output.');
    } catch {
        if (testContext) void testContext.close();
        log('The browser could not play the local test tone.', true);
    }
});
document.getElementById('voice-copy-log')?.addEventListener('click', async () => {
    const copyStatus = document.getElementById('voice-copy-status');
    try {
        await navigator.clipboard.writeText(`${mediaStats.textContent}\n${diagnosticLog.textContent}`);
        copyStatus.textContent = 'Diagnostics copied.';
    } catch {
        copyStatus.textContent = 'Clipboard unavailable. Select and copy the diagnostic text.';
    }
});
window.addEventListener('pagehide', () => {
    if (start) finish(true);
});
