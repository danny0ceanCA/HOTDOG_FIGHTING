const panel = document.getElementById('voice-interview');
const guestSpeaker = ['Coach', 'Promoter', 'Guest', 'Demo'].includes(panel?.dataset.speaker) ? panel.dataset.speaker : 'Fighter';
const start = document.getElementById('start-voice');
const end = document.getElementById('end-voice');
const audio = document.getElementById('interviewer-audio');
const micRecovery = document.getElementById('mic-recovery');
const micMessage = document.getElementById('mic-message');
const reconnectMic = document.getElementById('reconnect-mic');
const status = document.getElementById('voice-status');
const time = document.getElementById('voice-time');
const submission = document.getElementById('voice-submission');
const transcriptField = document.getElementById('voice-transcript');
const demo = submission?.dataset.demo !== undefined;
const reusableDemo = demo && Boolean(submission?.dataset.checkpointUrl);
const demoOutcomeKey = demo && 'hotdog.pending-demo.' + submission.dataset.demo;
let demoSessionAccepted = false;
let demoPageLeaving = false;
const diagnostics = document.getElementById('voice-diagnostics');
const diagnosticLog = document.getElementById('voice-log');
const mediaStats = document.getElementById('voice-media-stats');
const playbackButton = document.getElementById('voice-direct');
const entries = [];
const fragments = [];
let peer;
let channel;
let microphone;
let micSender;
let playbackContext;
let remoteTrack;
let boosted = false;
let speechReceived = false;
let reportedSilence = false;
let modelReady = false;
let wrapStage = 0;
let greetingTimer;
let replyTimer;
let sessionTimer;
let deadline;
let wrapCueSeconds = 60;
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
const chunkSize = 32;
const partialMessage = 'Your call was interrupted. Submit the captured answers to finish this interview.';
let partialRecovery = false;
let hasGuestWords = false;
let checkpointTimer, checkpointInFlight = 0, checkpointSaved = 0;
let lastCheckpointAttempt = -Infinity;

function journalKey(index) {
    return pendingKey + '.part.' + index;
}

function journalFragment() {
    if (!pendingKey) return;
    const index = Math.floor((fragments.length - 1) / chunkSize);
    // Limit synchronous browser storage work to the latest few deltas.
    try { window.sessionStorage.setItem(journalKey(index), JSON.stringify(fragments.slice(index * chunkSize))); }
    catch { /* Private server checkpoints can still succeed when browser storage is unavailable. */ }
}

function clearPendingTranscript() {
    if (!pendingKey) return;
    try {
        const storage = window.sessionStorage;
        storage.removeItem(pendingKey);
        for (let i = 0; storage.getItem(journalKey(i)) !== null; i++) storage.removeItem(journalKey(i));
    } catch { /* Browser storage can be disabled. */ }
}

function showCapturedAnswers(transcript) {
    const review = document.getElementById('captured-answers');
    if (!review) return;
    document.getElementById('captured-turns').textContent = transcript.map(([speaker, text]) => speaker + ': ' + text).join('\n\n');
    review.hidden = false;
}

function restoreTranscript() {
    if (!pendingKey) return;
    const candidates = [];
    let server;
    try {
        server = JSON.parse(document.getElementById('voice-checkpoint')?.textContent || 'null');
        if (server) candidates.push(server);
    } catch { /* The tab may have its own copy. */ }
    try {
        const storage = window.sessionStorage;
        const pending = JSON.parse(storage.getItem(pendingKey));
        if (pending) candidates.push(Array.isArray(pending) ? {transcript: pending, complete: true, sequence: 0} : pending);
        const captured = [];
        for (let index = 0; ; index++) {
            const chunk = JSON.parse(storage.getItem(journalKey(index)));
            if (!Array.isArray(chunk)) break;
            captured.push(...chunk);
            if (chunk.length < chunkSize) break;
        }
        if (captured.length) candidates.push({sequence: captured.length, transcript: transcriptTurns(captured)});
    } catch { /* A denied or incomplete tab journal does not block server recovery. */ }
    let best = candidates.filter(c => Array.isArray(c.transcript) &&
        c.transcript.some(t => Array.isArray(t) && t[0] === guestSpeaker && typeof t[1] === 'string' && t[1].trim()))
        .sort((a, b) => b.sequence - a.sequence || Number(!!b.complete) - Number(!!a.complete))[0];
    if (!best) return;
    if (server && best.complete && server.sequence === best.sequence &&
        JSON.stringify(server.transcript) !== JSON.stringify(best.transcript)) best = server;
    partialRecovery = !best.complete;
    transcriptField.value = JSON.stringify(best.transcript);
    if (submission.elements.sequence && best.sequence) submission.elements.sequence.value = String(best.sequence);
    submission.hidden = false;
    if (start) start.disabled = true;
    if (partialRecovery) showCapturedAnswers(best.transcript);
    status.textContent = partialRecovery
        ? 'If your call was interrupted, submit the captured answers to finish. If you are still talking in another tab, finish there.'
        : 'This tab recovered your unsent interview.';
    if (!partialRecovery && submission.dataset.thanks) void sendTranscript();
}

function scheduleCheckpoint() {
    if (!hasGuestWords || !submission?.dataset.checkpointUrl || finished || checkpointTimer ||
        checkpointInFlight || checkpointSaved === fragments.length) return;
    const delay = Math.max(0, 5000 - (performance.now() - lastCheckpointAttempt));
    if (!delay) { void saveCheckpoint(); return; }
    checkpointTimer = setTimeout(() => { checkpointTimer = null; void saveCheckpoint(); }, delay);
}

function canKeepUploadAlive(leavingPage, transcript) {
    // Larger keepalive uploads are rejected by browsers before they reach the server.
    // Leave room under the 64 KiB quota for the other multipart fields and boundaries.
    return leavingPage && new Blob([transcript]).size < 60 * 1024;
}

async function saveCheckpoint(leavingPage = false) {
    const url = submission?.dataset.checkpointUrl;
    const sequence = fragments.length;
    if (!url || !hasGuestWords || sequence <= Math.max(checkpointInFlight, checkpointSaved)) return;
    checkpointInFlight = sequence;
    lastCheckpointAttempt = performance.now();
    const body = new FormData();
    body.set('csrf', submission.elements.csrf.value);
    body.set('sequence', String(sequence));
    body.set('transcript', JSON.stringify(transcriptTurns(fragments)));
    const request = new AbortController();
    const timeout = setTimeout(() => request.abort(), 12000);
    try {
        const response = await fetch(url, {method: 'POST', body,
            keepalive: canKeepUploadAlive(leavingPage, body.get('transcript')), signal: request.signal});
        if (response.status === 204) checkpointSaved = Math.max(checkpointSaved, sequence);
    } catch { /* Leave the live call running; retry the latest checkpoint. */ }
    finally {
        clearTimeout(timeout);
        if (checkpointInFlight === sequence) checkpointInFlight = 0;
        scheduleCheckpoint();
    }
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
    if (demo) markVoiceReady();
    speechReceived = true;
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    if (reportedSilence) {
        reportedSilence = false;
        status.textContent = 'Hotdog responded. Press play on the audio control if you still can’t hear him.';
    }
}

function stopConnection() {
    if (micRecovery) micRecovery.hidden = true;
    clearInterval(clock);
    clearInterval(mediaClock);
    clearTimeout(forceClose);
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    clearTimeout(sessionTimer);
    microphone?.getTracks().forEach(track => track.stop());
    channel?.close();
    peer?.close();
    peer = undefined;
    audio.srcObject = null;
    playbackContext?.close().catch(() => {});
    playbackContext = null;
    audio.hidden = true;
    playbackButton.disabled = true;
    time.textContent = '';
    end.disabled = true;
}

function watchMicrophone(track) {
    if (!micRecovery) return;  // A call page opened before the reconnect control was deployed.
    const update = () => {
        if (track !== micSender?.track || finished || closing) return;
        const ended = track.readyState === 'ended';
        micRecovery.hidden = !ended && !track.muted;
        if (micRecovery.hidden) return;
        micMessage.textContent = ended
            ? 'Your microphone disconnected. Reconnect it, then repeat anything Hotdog missed.'
            : 'Your microphone is muted. Check your device or reconnect your microphone, then repeat anything Hotdog missed.';
        log(ended ? 'Microphone track ended.' : 'Microphone input muted.');
    };
    for (const event of ['mute', 'unmute', 'ended']) track.addEventListener(event, update);
    update();
}

reconnectMic?.addEventListener('click', async () => {
    if (closing || finished || !micSender || reconnectMic.disabled) return;
    const sender = micSender;
    reconnectMic.disabled = true;
    let replacement;
    try {
        replacement = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (closing || finished || sender !== micSender) return;
        const track = replacement.getAudioTracks()[0];
        if (!track || track.readyState === 'ended') throw new Error('No active microphone');
        await sender.replaceTrack(track);
        if (closing || finished || sender !== micSender) return;
        microphone.getTracks().forEach(previous => previous.stop());
        microphone = replacement;
        replacement = null;
        watchMicrophone(track);
        if (!track.muted) status.textContent = 'Your microphone is connected. Repeat anything Hotdog missed.';
        log('Microphone reconnected to the current call.');
    } catch {
        if (closing || finished || sender !== micSender) return;
        micMessage.textContent = 'Could not reconnect the microphone. Check your device and microphone permission, then try again.';
        log('Microphone reconnection failed.');
    } finally {
        replacement?.getTracks().forEach(track => track.stop());
        reconnectMic.disabled = false;
    }
});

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
        if (finished || connection !== peer) return;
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

function isSpeakerHandoff(turn, other, part) {
    if (!other || other.end <= turn.end || other.end > part.start) return false;
    // Some transcript turns start with a bare word, even after a full question.
    if (other.start >= turn.end && /[?？]["'’”]?\s*$/u.test(other.text)) return true;
    const continuesWord = /[\p{L}\p{N}]$/u.test(turn.text) && /^[\p{L}\p{N}]/u.test(part.text);
    return !continuesWord && (other.lastStart >= turn.end || /[.?!…]["'’”]?\s*$/u.test(turn.text));
}

function transcriptTurns(fragments) {
    // Each channel's text deltas arrive in order. Its audio timestamps are approximate.
    const lastStart = new Map();
    let latestStart = 0;
    const timed = fragments.map(({speaker, text, start, end}) => {
        start = Math.max(lastStart.get(speaker) ?? 0, Number.isFinite(start) ? start : latestStart);
        end = Math.max(start, Number.isFinite(end) ? end : start);
        lastStart.set(speaker, start);
        latestStart = Math.max(latestStart, start);
        return {speaker, text, start, end};
    }).sort((a, b) => a.start - b.start);

    const turns = [];
    const currentBySpeaker = new Map();
    for (const part of timed) {
        let turn = currentBySpeaker.get(part.speaker);
        const other = currentBySpeaker.get(part.speaker === 'Interviewer' ? guestSpeaker : 'Interviewer');
        // A backchannel can overlap several syllables. A completed response between
        // turns can also start before the end of the preceding question.
        const startsNewText = turn && part.text.trim() && turn.text.trim() &&
            (part.start - turn.end >= 1400 || isSpeakerHandoff(turn, other, part));
        if (!turn || startsNewText) {
            turn = {speaker: part.speaker, text: '', start: part.start, end: part.end};
            currentBySpeaker.set(part.speaker, turn);
            turns.push(turn);
        }
        turn.text += part.text;
        turn.lastStart = part.start;
        turn.end = Math.max(turn.end, part.end);
    }
    return turns.filter(turn => turn.text.trim()).map(turn => [turn.speaker, turn.text]);
}

function finish(leavingPage = false, interrupted = false) {
    if (finished) return;
    finished = true;
    clearTimeout(checkpointTimer);
    stopConnection();
    if (demo) {
        if (demoSessionAccepted) reportDemoOutcome(interrupted || !speechReceived || !hasGuestWords, leavingPage);
        return;
    }
    const transcript = transcriptTurns(fragments);
    if (!transcript.some(([speaker]) => speaker === guestSpeaker)) {
        clearPendingTranscript();
        status.textContent = 'The interview ended before any of your answers were transcribed.';
        return;
    }
    transcriptField.value = JSON.stringify(transcript);
    if (submission.elements.sequence) submission.elements.sequence.value = String(fragments.length);
    submission.hidden = false;
    partialRecovery = interrupted;
    if (interrupted) {
        status.textContent = partialMessage;
        showCapturedAnswers(transcript);
        void saveCheckpoint(leavingPage);
        return;
    }
    rememberCompletedTranscript();
    status.textContent = 'Voice interview ended.';
    if (submission.dataset.thanks) void sendTranscript(leavingPage);
}

function reportDemoOutcome(interrupted, leavingPage) {
    const outcome = interrupted ? 'interrupted' : 'complete';
    if (reusableDemo && hasGuestWords) {
        transcriptField.value = JSON.stringify(transcriptTurns(fragments));
        submission.elements.sequence.value = String(fragments.length);
    }
    submission.elements.demo_outcome.value = outcome;
    try { window.sessionStorage.setItem(demoOutcomeKey, outcome); }
    catch { /* The Finish demo button can still retry. */ }
    submission.hidden = false;
    void sendTranscript(leavingPage);
}

function nearDemoCutoff() {
    // A server hangup can arrive before the client clock accounts for the response transit time.
    return demo && deadline !== undefined && deadline - performance.now() <= 1500;
}

function rememberCompletedTranscript() {
    if (!pendingKey) return;
    try {
        window.sessionStorage.setItem(pendingKey, JSON.stringify({complete: true,
            sequence: Number(submission.elements.sequence?.value) || 0, transcript: JSON.parse(transcriptField.value)}));
    } catch { /* Keep the form usable. */ }
}

async function sendTranscript(leavingPage = false) {
    if (sendingTranscript || transcriptDelivered || (!demo && !transcriptField.value)) return;
    sendingTranscript = true;
    const button = submission.querySelector('button[type="submit"]');
    button.disabled = true;
    status.textContent = demo ? 'Finishing the demo…' : 'Sending the interview transcript…';
    const upload = new AbortController();
    const timer = setTimeout(() => upload.abort(), 20000);
    try {
        const response = await fetch(submission.action, {
            method: 'POST', body: new FormData(submission),
            keepalive: demo && !reusableDemo ? leavingPage :
                canKeepUploadAlive(leavingPage, transcriptField.value), signal: upload.signal
        });
        const receiptUrl = submission.dataset.receiptUrl || submission.dataset.thanks;
        if (response.ok && response.redirected && new URL(response.url).pathname === receiptUrl) {
            transcriptDelivered = true;
            clearPendingTranscript();
            if (demo) {
                try { window.sessionStorage.removeItem(demoOutcomeKey); }
                catch { /* The server has already recorded the result. */ }
            }
            if (leavingPage) status.textContent = demo ? 'Demo complete.' : 'Interview transcript sent.';
            else window.location.assign(response.url);
            return;
        }
        if (!demo && response.status === 409) {
            partialRecovery = true;
            status.textContent = 'The desk has a different saved version. Reload this interview to check the latest answers.';
            button.disabled = false;
            return;
        }
    } catch {
        // The transcript remains in the form for a manual retry.
    } finally {
        clearTimeout(timer);
        sendingTranscript = false;
    }
    status.textContent = demo ? 'Use Finish demo to try again.'
        : 'Your transcript has not been confirmed. Keep this tab open and use Submit interview to try again.';
    button.disabled = false;
}

if (submission?.dataset.receiptUrl) {
    submission.addEventListener('submit', event => {
        event.preventDefault();
        partialRecovery = false;
        if (!demo) rememberCompletedTranscript();
        void sendTranscript();
    });
    if (!demo) window.addEventListener('online', () => {
        if (!partialRecovery && submission.dataset.thanks && transcriptField.value) void sendTranscript();
        else scheduleCheckpoint();
    });
    if (!demo || reusableDemo) document.addEventListener('visibilitychange', () => {
        // Backgrounding can be the last observable event before a phone discards the tab.
        if (document.visibilityState !== 'hidden' || finished || checkpointInFlight) return;
        clearTimeout(checkpointTimer);
        checkpointTimer = null;
        void saveCheckpoint(true);
    });
    if (demo) {
        let outcome;
        try { outcome = window.sessionStorage.getItem(demoOutcomeKey); }
        catch { /* Browser storage is optional. */ }
        if (outcome === 'complete' || outcome === 'interrupted') {
            submission.elements.demo_outcome.value = outcome;
            submission.hidden = false;
            void sendTranscript();
        }
    } else restoreTranscript();
} else if (receipt?.dataset.receiptKey) {
    clearPendingTranscript();
}

function endInterview() {
    if (closing || finished) return;
    closing = true;
    if (micRecovery) micRecovery.hidden = true;
    end.disabled = true;
    clearTimeout(greetingTimer);
    clearTimeout(replyTimer);
    log('Ending the interview.');
    microphone?.getTracks().forEach(track => track.stop());
    status.textContent = demo ? 'Ending the demo…' : 'Finishing the transcript…';
    if (channel?.readyState !== 'open') {
        finish();
        return;
    }
    forceClose = setTimeout(finish, 4000);
    channel.send(JSON.stringify({ type: 'session.close' }));
}

function updateInterviewClock() {
    const seconds = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    const prefix = seconds <= wrapCueSeconds ? 'Wrapping up · ' : '';
    time.textContent = `${prefix}${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} remaining`;
    if (seconds === 0) {
        endInterview();
        return;
    }
    if (seconds > wrapCueSeconds || closing || finished || !modelReady || channel?.readyState !== 'open') return;
    const finalSeconds = Math.max(1, Math.min(12, Math.floor(wrapCueSeconds / 2)));
    const stage = seconds <= finalSeconds ? 2 : 1;
    if (stage <= wrapStage) return;
    const guidance = stage === 1
        ? 'Begin wrapping up now. Let the guest finish their thought. If there is room, ask one short final question and listen to the answer. Then thank them by name and say goodbye.'
        : 'The call is nearly over. Let the guest finish their sentence. At the next pause, give a brief thank-you and say goodbye. Ask no more questions. If you already said goodbye, stay quiet.';
    try {
        channel.send(JSON.stringify({ type: 'session.instructions.append', event_id: `hotdog-wrap-${stage}`,
            delegation_id: null, content: `About ${seconds} seconds left. ${guidance}` }));
    } catch {
        return; // The connection can close between checking the channel and sending.
    }
    wrapStage = stage;
    log(stage === 1 ? 'Wrap-up cue sent to Hotdog.' : 'Final goodbye cue sent to Hotdog.');
}

function markVoiceReady() {
    if (modelReady || closing || finished) return;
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
            log('No Hotdog audio or transcript arrived after the greeting retry.', true);
            if (demo) {
                finish(false, true);
                return;
            }
            status.textContent = 'Hotdog has not responded. Open Troubleshoot audio to check your microphone and speakers, or end the interview.';
        }, 10000);
    }, 8000);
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
    let retryable = false;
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
        const connection = new RTCPeerConnection();
        peer = connection;
        connection.addEventListener('connectionstatechange', () => {
            if (finished || connection !== peer) return;
            log(`WebRTC connection: ${connection.connectionState}.`, connection.connectionState === 'failed');
            if (connection.connectionState === 'failed') {
                finish(false, !closing && !nearDemoCutoff());
                if (!speechReceived && !hasGuestWords && !demoSessionAccepted) {
                    status.textContent = 'The browser could not establish the voice connection.';
                }
            }
        });
        connection.addEventListener('track', ({ track }) => {
            if (finished || connection !== peer) return;
            remoteTrack = track;
            playbackButton.disabled = false;
            log('Hotdog’s audio track arrived.');
            playRemote();
        });
        const inputTrack = microphone.getAudioTracks()[0];
        if (!inputTrack || inputTrack.readyState === 'ended') throw new DOMException('Microphone unavailable.', 'NotFoundError');
        micSender = connection.addTrack(inputTrack, microphone);
        watchMicrophone(inputTrack);
        channel = connection.createDataChannel('oai-events');
        channel.addEventListener('open', () => {
            if (finished || connection !== peer) return;
            log('Interview event channel opened.');
            // Standalone guests receive transcript events only. Session snapshots carry private notes.
            if (guestSpeaker === 'Guest') markVoiceReady();
        });
        channel.addEventListener('message', ({ data }) => {
            if (finished || connection !== peer) return;
            let event;
            try { event = JSON.parse(data); } catch { return; }
            if (!event || typeof event.type !== 'string') return;
            if (event.type === 'session.started') {
                markVoiceReady();
            } else if (event.type === 'session.closed') {
                log(`Voice session ended (${safeCode(event.reason) || 'reason unavailable'}).`);
                const normalClose = event.reason === 'close_requested' || event.reason === 'expired' ||
                    (!event.reason && nearDemoCutoff());
                finish(false, !closing && !normalClose);
            } else if (event.type === 'error') {
                log(`Voice session error (${safeCode(event.error?.code) || 'code unavailable'}).`, true);
            } else if (event.type === 'session.input_transcript.delta' || event.type === 'session.output_transcript.delta') {
                if (typeof event.delta !== 'string' || !event.delta) return;
                const speaker = event.type === 'session.input_transcript.delta' ? guestSpeaker : 'Interviewer';
                if (!fragments.some(fragment => fragment.speaker === speaker)) {
                    log(`First ${speaker === guestSpeaker ? 'microphone' : 'Hotdog'} transcript received.`);
                }
                if (speaker === 'Interviewer' && !speechReceived) noteResponse();
                if (speaker === guestSpeaker && event.delta.trim()) hasGuestWords = true;
                if (demo && !reusableDemo) return;
                fragments.push({ speaker, text: event.delta, start: event.start_ms, end: event.end_ms });
                journalFragment();
                scheduleCheckpoint();
            }
        });
        channel.addEventListener('close', () => {
            if (finished || connection !== peer) return;
            log('Interview event channel disconnected.', !closing);
            const reachedGuestDeadline = nearDemoCutoff() || (guestSpeaker === 'Guest' && performance.now() >= deadline);
            finish(false, !closing && !reachedGuestDeadline);
        });
        status.textContent = 'Connecting to the AI interviewer…';
        await connection.setLocalDescription(await connection.createOffer());
        if (finished) return;
        await waitForIce(connection);
        if (finished) return;
        if (micSender.track.readyState === 'ended') throw new DOMException('Microphone disconnected.', 'NotFoundError');
        log('Browser prepared its voice connection.');
        const form = new FormData();
        form.set('csrf', submission.elements.csrf.value);
        form.set('sdp', connection.localDescription.sdp);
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
        if (finished) {
            // The browser can disconnect while the server is still creating its voice session.
            if (demo && response.ok && typeof result?.sdp === 'string') {
                reportDemoOutcome(true, demoPageLeaving);
            }
            return;
        }
        if (!response.ok) {
            retryable = demo && result?.retryable === true;
            const message = typeof result?.error === 'string' && result.error && !providerBrand.test(result.error)
                ? result.error : `The interview service returned HTTP ${response.status}.`;
            throw new Error(message);
        }
        log('Voice session request accepted.');
        demoSessionAccepted = demo;
        stage = 'WebRTC negotiation';
        deadline = performance.now() + result.seconds_remaining * 1000;
        wrapCueSeconds = Math.max(1, Math.min(60, Math.ceil(result.seconds_remaining * 0.3)));
        clock = setInterval(updateInterviewClock, 250);
        sessionTimer = setTimeout(() => {
            if (modelReady || finished) return;
            log('The browser is still waiting for the voice session to start.', true);
            if (demo) {
                finish(false, true);
                return;
            }
            status.textContent = 'The voice connection did not finish starting.';
            end.disabled = false;
        }, 15000);
        await connection.setRemoteDescription({ type: 'answer', sdp: result.sdp });
        if (finished) return;
        void reportMedia(connection);
        mediaClock = setInterval(() => void reportMedia(connection), 2000);
    } catch (error) {
        if (demoSessionAccepted) {
            log('The demo voice connection could not be established.', true);
            finish(false, true);
            return;
        }
        finished = true;
        stopConnection();
        const message = error.name === 'NotAllowedError' ? 'Microphone access was declined.'
            : error.name === 'NotFoundError' ? 'No active microphone was found. Connect a microphone and try again.'
            : stage === 'voice session setup' && error.name === 'Error' ? error.message
                : `Could not complete ${stage} (${safeCode(error.name) || 'unknown error'}).`;
        log(message, true);
        status.textContent = message;
        start.disabled = attempted && !retryable;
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
    if (demo) demoPageLeaving = true;
    if (start && !transcriptField?.value) finish(true, !closing);
});
