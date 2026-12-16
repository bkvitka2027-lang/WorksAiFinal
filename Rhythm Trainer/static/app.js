const $ = (id) => document.getElementById(id);
let audioCtx = null;
let metroInterval = null;
let currentBeat = 0;
let isMetroRunning = false;
let currentExercise = null;
let playTimeout = null;
let isTraining = false;
let expectedTaps = [];
let actualTaps = [];
let trainEndTimeout = null;
let trainMetroTicks = [];
let tunerStream = null;
let tunerAnalyser = null;
let tunerRunning = false;
let tunerData = null;
let chordCache = {};
let tuningCache = {};
let guideHistory = [];

function initAudio() {
    if (!audioCtx) {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (audioCtx.state === "suspended") {
        audioCtx.resume();
    }
}

function playClick(isAccent, time) {
    if (!audioCtx) initAudio();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.frequency.value = isAccent ? 1200 : 800;
    gain.gain.setValueAtTime(0.001, time);
    gain.gain.exponentialRampToValueAtTime(0.8, time + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.06);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(time);
    osc.stop(time + 0.07);
}

function playTone(freq, duration, time, volume = 0.5, type = "sine") {
    if (!audioCtx) initAudio();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.frequency.value = freq;
    osc.type = type;
    gain.gain.setValueAtTime(0.001, time);
    gain.gain.exponentialRampToValueAtTime(volume, time + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, time + duration);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(time);
    osc.stop(time + duration + 0.02);
}

function playGuitarString(freq, time, volume = 0.35, duration = 2.2) {
    if (!audioCtx) initAudio();
    const osc = audioCtx.createOscillator();
    const osc2 = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const filter = audioCtx.createBiquadFilter();
    osc.type = "triangle";
    osc.frequency.value = freq;
    osc2.type = "sawtooth";
    osc2.frequency.value = freq * 2.0;
    const osc2Gain = audioCtx.createGain();
    osc2Gain.gain.value = 0.15;
    filter.type = "lowpass";
    filter.frequency.value = 3200;
    filter.Q.value = 0.8;
    gain.gain.setValueAtTime(0.0001, time);
    gain.gain.exponentialRampToValueAtTime(volume, time + 0.008);
    gain.gain.exponentialRampToValueAtTime(volume * 0.5, time + 0.15);
    gain.gain.exponentialRampToValueAtTime(0.0001, time + duration);
    osc.connect(filter);
    osc2.connect(osc2Gain);
    osc2Gain.connect(filter);
    filter.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(time);
    osc2.start(time);
    osc.stop(time + duration + 0.05);
    osc2.stop(time + duration + 0.05);
}

function playUkuleleString(freq, time, volume = 0.35, duration = 1.8) {
    if (!audioCtx) initAudio();
    const osc = audioCtx.createOscillator();
    const osc2 = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const filter = audioCtx.createBiquadFilter();
    osc.type = "triangle";
    osc.frequency.value = freq;
    osc2.type = "sine";
    osc2.frequency.value = freq * 2.0;
    const osc2Gain = audioCtx.createGain();
    osc2Gain.gain.value = 0.2;
    filter.type = "lowpass";
    filter.frequency.value = 3800;
    filter.Q.value = 0.7;
    gain.gain.setValueAtTime(0.0001, time);
    gain.gain.exponentialRampToValueAtTime(volume, time + 0.006);
    gain.gain.exponentialRampToValueAtTime(volume * 0.5, time + 0.12);
    gain.gain.exponentialRampToValueAtTime(0.0001, time + duration);
    osc.connect(filter);
    osc2.connect(osc2Gain);
    osc2Gain.connect(filter);
    filter.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(time);
    osc2.start(time);
    osc.stop(time + duration + 0.05);
    osc2.stop(time + duration + 0.05);
}

document.querySelectorAll(".tab").forEach(tab => {
    tab.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
        tab.classList.add("active");
        $(`tab-${tab.dataset.tab}`).classList.add("active");
        if (tab.dataset.tab === "history") loadHistory();
        if (tab.dataset.tab === "chords") loadChords();
        if (tab.dataset.tab === "tuner") loadTunings();
    });
});

$("metro-toggle").addEventListener("click", () => {
    initAudio();
    if (isMetroRunning) {
        clearInterval(metroInterval);
        isMetroRunning = false;
        $("metro-toggle").textContent = "Старт";
        return;
    }
    isMetroRunning = true;
    $("metro-toggle").textContent = "Стоп";
    const bpm = parseInt($("bpm-slider").value);
    const interval = (60 / bpm) * 1000;
    currentBeat = 0;
    const indicator = $("beat-indicator");
    const beats = parseInt($("time-sig").value.split("/")[0]);
    indicator.innerHTML = "";
    for (let i = 0; i < beats; i++) {
        const d = document.createElement("div");
        d.className = "beat-dot";
        d.id = "dot-" + i;
        indicator.appendChild(d);
    }
    function tick() {
        if (!isMetroRunning) return;
        const isAccent = currentBeat === 0;
        playClick(isAccent, audioCtx.currentTime);
        document.querySelectorAll(".beat-dot").forEach(d => d.style.background = "#30363d");
        const dot = $("dot-" + currentBeat);
        if (dot) dot.style.background = isAccent ? "#3fb950" : "#2ea043";
        currentBeat = (currentBeat + 1) % beats;
    }
    tick();
    metroInterval = setInterval(tick, interval);
});

$("bpm-slider").addEventListener("input", (e) => {
    $("bpm-value").textContent = e.target.value;
    if (isMetroRunning) {
        clearInterval(metroInterval);
        $("metro-toggle").click();
        $("metro-toggle").click();
    }
});

$("generate-btn").addEventListener("click", async () => {
    try {
        const res = await fetch("/api/exercises/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ difficulty: $("difficulty").value, time_signature: $("ex-time-sig").value })
        });
        if (!res.ok) {
            alert("Помилка генерації");
            return;
        }
        const ex = await res.json();
        currentExercise = ex;
        $("exercise-info").style.display = "block";
        $("ex-ts").textContent = ex.time_signature;
        $("ex-bpm").textContent = ex.bpm;
        $("train-result").textContent = "";
        $("pattern-display").innerHTML = "";
        const bars = ex.bars && ex.bars.length ? ex.bars : [ex.pattern];
        bars.forEach((bar) => {
            const barDiv = document.createElement("div");
            barDiv.className = "bar-row";
            bar.forEach(note => {
                const block = document.createElement("div");
                block.className = "note-block";
                block.textContent = note.duration === 1 ? "♩" : note.duration === 0.5 ? "♪" : "♬";
                if (note.accent) block.classList.add("accent");
                barDiv.appendChild(block);
            });
            $("pattern-display").appendChild(barDiv);
        });
    } catch (e) {
        alert("Помилка генерації");
    }
});

$("play-pattern-btn").addEventListener("click", () => {
    if (!currentExercise) {
        alert("Спочатку згенеруйте вправу!");
        return;
    }
    if (playTimeout) clearTimeout(playTimeout);
    initAudio();
    const ex = currentExercise;
    const secondsPerBeat = 60.0 / ex.bpm;
    let time = audioCtx.currentTime + 0.1;
    const blocks = document.querySelectorAll(".note-block");
    let idx = 0;
    const bars = ex.bars && ex.bars.length ? ex.bars : [ex.pattern];
    bars.forEach(bar => {
        bar.forEach(note => {
            const block = blocks[idx];
            const delay = (time - audioCtx.currentTime) * 1000;
            setTimeout(() => {
                blocks.forEach(b => b.classList.remove("playing"));
                if (block) block.classList.add("playing");
            }, delay);
            playTone(note.accent ? 880 : 440, note.duration * secondsPerBeat * 0.8, time, note.accent ? 0.7 : 0.5);
            time += note.duration * secondsPerBeat;
            idx++;
        });
    });
    const totalMs = (time - audioCtx.currentTime) * 1000;
    playTimeout = setTimeout(() => {
        blocks.forEach(b => b.classList.remove("playing"));
    }, totalMs + 200);
});

$("train-btn").addEventListener("click", () => {
    if (!currentExercise) return;
    initAudio();
    isTraining = true;
    expectedTaps = [];
    actualTaps = [];
    $("train-hint").style.display = "block";
    const resultEl = $("train-result");
    const ex = currentExercise;
    const secondsPerBeat = 60.0 / ex.bpm;
    const interval = (60 / ex.bpm) * 1000;
    const countdownMs = 3000;
    const startTime = performance.now() + countdownMs;
    let currentTime = startTime;
    const blocks = document.querySelectorAll(".note-block");
    const bars = ex.bars && ex.bars.length ? ex.bars : [ex.pattern];
    bars.forEach(bar => {
        bar.forEach(note => {
            expectedTaps.push(currentTime);
            currentTime += note.duration * secondsPerBeat * 1000;
        });
    });
    const totalDuration = currentTime - startTime;

    let countdown = 3;
    resultEl.style.color = "#e6edf3";
    resultEl.textContent = `Приготуйтесь... ${countdown}`;
    const countdownInterval = setInterval(() => {
        countdown -= 1;
        if (countdown > 0) {
            resultEl.textContent = `Приготуйтесь... ${countdown}`;
        } else {
            clearInterval(countdownInterval);
            resultEl.textContent = "Тримайте ритм!";
        }
    }, 1000);

    trainMetroTicks = [];
    for (let t = countdownMs; t <= countdownMs + totalDuration; t += interval) {
        const tickIndex = Math.round((t - countdownMs) / interval);
        const id = setTimeout(() => {
            if (!isTraining) return;
            playClick(tickIndex === 0, audioCtx.currentTime);
        }, t);
        trainMetroTicks.push(id);
    }

    expectedTaps.forEach((expTime, i) => {
        const delay = expTime - performance.now();
        const block = blocks[i];
        const id = setTimeout(() => {
            if (!isTraining) return;
            blocks.forEach(b => b.classList.remove("playing"));
            if (block) block.classList.add("playing");
            playTone(660, 0.08, audioCtx.currentTime, 0.4);
        }, delay);
        trainMetroTicks.push(id);
    });

    trainEndTimeout = setTimeout(() => {
        isTraining = false;
        blocks.forEach(b => b.classList.remove("playing"));
        const totalExpected = expectedTaps.length;
        if (actualTaps.length === 0) {
            resultEl.textContent = "Ви не натиснули жодного разу. Спробуйте ще!";
            resultEl.style.color = "#f85149";
            return;
        }
        let totalDeviation = 0;
        let matched = 0;
        const tolerance = interval * 0.5;
        expectedTaps.forEach(exp => {
            const near = actualTaps.reduce((best, t) => Math.min(best, Math.abs(t - exp)), Infinity);
            totalDeviation += near;
            if (near < tolerance) matched++;
        });
        const avgDev = totalDeviation / actualTaps.length;
        const timingScore = Math.max(0, 100 - (avgDev / tolerance) * 100);
        const coverageScore = (matched / totalExpected) * 100;
        const accuracy = Math.round(timingScore * 0.5 + coverageScore * 0.5);
        resultEl.textContent = `Точність: ${accuracy}% (влучно: ${matched}/${totalExpected})`;
        resultEl.style.color = accuracy > 70 ? "#3fb950" : (accuracy > 40 ? "#d29922" : "#f85149");
        fetch("/api/sessions", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                exercise_id: ex.exercise_id,
                accuracy: accuracy,
                time_signature: ex.time_signature,
                bpm: ex.bpm,
                duration_seconds: Math.max(1, totalDuration / 1000)
            })
        }).catch(() => {});
    }, countdownMs + totalDuration + 800);
});

document.addEventListener("keydown", (e) => {
    if (!isTraining) return;
    if (e.code === "Space" || e.code === "Enter") {
        e.preventDefault();
        actualTaps.push(performance.now());
        const resultEl = $("train-result");
        resultEl.textContent = "Удар!";
        resultEl.style.color = "#3fb950";
        setTimeout(() => {
            if (isTraining) resultEl.textContent = "Тримайте ритм...";
        }, 100);
    }
});

async function loadChords() {
    const instrument = $("instrument").value;
    try {
        const res = await fetch("/api/chords?instrument=" + instrument);
        const chords = await res.json();
        chordCache[instrument] = chords;
        $("chord-list").innerHTML = "";
        chords.forEach(c => {
            const btn = document.createElement("button");
            btn.className = "chord-btn";
            btn.textContent = c.name;
            btn.onclick = () => selectChord(c);
            $("chord-list").appendChild(btn);
        });
    } catch (e) {}
}

function selectChord(chord) {
    $("chord-detail").style.display = "block";
    $("chord-name").textContent = chord.name;
    $("chord-fingering").textContent = chord.fingering;
    const svg = $("chord-svg");
    svg.innerHTML = "";
    const strings = chord.instrument === "guitar" ? 6 : 4;
    const frets = 5, left = 30, top = 40, width = 180, height = 200;
    const stringGap = width / (strings - 1);
    const fretGap = height / frets;
    for (let i = 0; i < strings; i++) {
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("x1", left + i * stringGap); line.setAttribute("y1", top);
        line.setAttribute("x2", left + i * stringGap); line.setAttribute("y2", top + height);
        line.setAttribute("stroke", "#30363d"); line.setAttribute("stroke-width", 2);
        svg.appendChild(line);
    }
    for (let i = 0; i <= frets; i++) {
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("x1", left); line.setAttribute("y1", top + i * fretGap);
        line.setAttribute("x2", left + width); line.setAttribute("y2", top + i * fretGap);
        line.setAttribute("stroke", i === 0 ? "#e6edf3" : "#30363d");
        line.setAttribute("stroke-width", i === 0 ? 3 : 1.5);
        svg.appendChild(line);
    }
    chord.positions.forEach(pos => {
        if (pos.fret < 0) return;
        const x = left + pos.string * stringGap;
        if (pos.fret === 0) {
            const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            circle.setAttribute("cx", x); circle.setAttribute("cy", top - 12); circle.setAttribute("r", 7);
            circle.setAttribute("fill", "none"); circle.setAttribute("stroke", "#2ea043"); circle.setAttribute("stroke-width", 2);
            svg.appendChild(circle);
            return;
        }
        const y = top + (pos.fret - 0.5) * fretGap;
        const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        circle.setAttribute("cx", x); circle.setAttribute("cy", y); circle.setAttribute("r", 11);
        circle.setAttribute("fill", "#2ea043");
        svg.appendChild(circle);
        const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
        text.setAttribute("x", x); text.setAttribute("y", y + 5); text.setAttribute("text-anchor", "middle");
        text.setAttribute("fill", "#000"); text.setAttribute("font-weight", "bold"); text.setAttribute("font-size", "14");
        text.textContent = pos.finger;
        svg.appendChild(text);
    });
}

$("play-chord").addEventListener("click", async () => {
    initAudio();
    const instrument = $("instrument").value;
    const name = $("chord-name").textContent;
    const tunings = await loadTunings();
    const tuning = tunings.find(t => t.instrument === instrument);
    const chords = chordCache[instrument] || [];
    const chord = chords.find(c => c.name === name);
    if (!tuning || !chord) return;
    const startTime = audioCtx.currentTime;
    chord.positions.forEach((pos, i) => {
        if (pos.fret < 0) return;
        const baseFreq = tuning.strings[pos.string].frequency;
        const freq = baseFreq * Math.pow(2, pos.fret / 12);
        if (instrument === "guitar") {
            playGuitarString(freq, startTime + i * 0.04, 0.35, 2.4);
        } else {
            playUkuleleString(freq, startTime + i * 0.03, 0.35, 1.8);
        }
    });
});

$("instrument").addEventListener("change", loadChords);

async function loadTunings() {
    try {
        const res = await fetch("/api/tuner/tunings");
        const data = await res.json();
        data.forEach(t => tuningCache[t.instrument] = t);
        const sel = $("tuner-instrument");
        sel.innerHTML = "";
        data.forEach(t => {
            const opt = document.createElement("option");
            opt.value = t.instrument;
            opt.textContent = t.instrument;
            sel.appendChild(opt);
        });
        return data;
    } catch (e) {
        return [];
    }
}

async function loadTuningForInstrument() {
    const inst = $("tuner-instrument").value;
    try {
        const res = await fetch("/api/tuner/tuning/" + inst);
        if (!res.ok) return;
        const data = await res.json();
        const list = $("tuning-list");
        list.innerHTML = "";
        data.strings.forEach(s => {
            const div = document.createElement("div");
            div.className = "tuning-string";
            div.textContent = `${s.name} — ${s.frequency} Hz`;
            list.appendChild(div);
        });
    } catch (e) {}
}

$("tuner-instrument").addEventListener("change", loadTuningForInstrument);

$("tuner-toggle").addEventListener("click", async () => {
    if (tunerRunning) {
        tunerRunning = false;
        if (tunerStream) tunerStream.getTracks().forEach(t => t.stop());
        $("tuner-toggle").textContent = "Почати";
        $("tuner-note").textContent = "—";
        $("tuner-note").style.color = "#8b949e";
        $("tuner-indicator").style.left = "50%";
        $("tuner-cents").textContent = "0 cents";
        return;
    }
    try {
        initAudio();
        if (tunerStream) tunerStream.getTracks().forEach(t => t.stop());
        tunerStream = await navigator.mediaDevices.getUserMedia({
            audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true }
        });
        const source = audioCtx.createMediaStreamSource(tunerStream);
        const gainNode = audioCtx.createGain();
        gainNode.gain.value = 3.0;
        tunerAnalyser = audioCtx.createAnalyser();
        tunerAnalyser.fftSize = 8192;
        source.connect(gainNode);
        gainNode.connect(tunerAnalyser);
        $("tuner-toggle").textContent = "Зупинити";
        $("tuner-note").textContent = "Слухаю...";
        $("tuner-note").style.color = "#e6edf3";
        tunerRunning = true;
        tunerData = new Float32Array(tunerAnalyser.frequencyBinCount);
        updateTuner();
    } catch (e) {
        alert("Не вдалося отримати доступ до мікрофона.");
    }
});

function updateTuner() {
    if (!tunerRunning) return;
    tunerAnalyser.getFloatFrequencyData(tunerData);
    let maxAmp = -Infinity;
    let maxIndex = -1;
    const nyquist = audioCtx.sampleRate / 2;
    const binCount = tunerData.length;
    const minBin = Math.floor(30 / nyquist * binCount);
    const maxBin = Math.floor(2500 / nyquist * binCount);
    for (let i = minBin; i < maxBin; i++) {
        if (tunerData[i] > maxAmp) {
            maxAmp = tunerData[i];
            maxIndex = i;
        }
    }
    if (maxAmp > -90 && maxIndex > 0) {
        const alpha = tunerData[maxIndex - 1];
        const beta = tunerData[maxIndex];
        const gamma = tunerData[maxIndex + 1];
        const p = (alpha - gamma) / (2 * (alpha - 2 * beta + gamma));
        const trueIndex = maxIndex + (isNaN(p) ? 0 : p);
        const freq = trueIndex * (nyquist / binCount);
        if (freq > 20 && freq < 2500) {
            const noteNames = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
            const midi = 69 + 12 * Math.log2(freq / 440);
            const midiRound = Math.round(midi);
            const noteName = noteNames[(midiRound % 12 + 12) % 12];
            const octave = Math.floor(midiRound / 12) - 1;
            const cents = Math.round(1200 * Math.log2(freq / (440 * Math.pow(2, (midiRound - 69) / 12))));
            $("tuner-note").textContent = `${noteName}${octave}`;
            $("tuner-cents").textContent = `${cents > 0 ? "+" : ""}${cents} cents`;
            const clampedCents = Math.max(-50, Math.min(50, cents));
            $("tuner-indicator").style.left = `${50 + clampedCents}%`;
            if (Math.abs(cents) < 5) {
                $("tuner-indicator").style.background = "#2ea043";
                $("tuner-note").style.color = "#3fb950";
            } else if (Math.abs(cents) < 20) {
                $("tuner-indicator").style.background = "#d29922";
                $("tuner-note").style.color = "#e6edf3";
            } else {
                $("tuner-indicator").style.background = "#f85149";
                $("tuner-note").style.color = "#f85149";
            }
        }
    } else {
        $("tuner-note").textContent = "—";
        $("tuner-note").style.color = "#8b949e";
    }
    requestAnimationFrame(updateTuner);
}

async function loadHistory() {
    try {
        const res = await fetch("/api/sessions");
        const sessions = await res.json();
        if (sessions.length === 0) {
            $("history-list").innerHTML = "<p class='hint'>Історія порожня</p>";
            return;
        }
        $("history-list").innerHTML = sessions.map(s =>
            `<div class="history-item">Розмір: ${s.time_signature} | BPM: ${s.bpm} | Точність: <b>${s.accuracy}%</b></div>`
        ).join("");
    } catch (e) {}
}

function appendGuideMessage(role, text) {
    const chat = $("guide-chat");
    const div = document.createElement("div");
    div.className = `chat-msg ${role}`;
    div.textContent = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

async function sendGuideQuestion() {
    const input = $("guide-input");
    const question = input.value.trim();
    if (!question) return;
    input.value = "";
    appendGuideMessage("user", question);
    guideHistory.push({ role: "user", content: question });
    const sendBtn = $("guide-send");
    sendBtn.disabled = true;
    appendGuideMessage("assistant", "Думаю...");
    const thinkingEl = $("guide-chat").lastChild;
    try {
        const res = await fetch("/api/guide/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question, history: guideHistory.slice(-10) })
        });
        const data = await res.json();
        thinkingEl.remove();
        appendGuideMessage("assistant", data.answer);
        guideHistory.push({ role: "assistant", content: data.answer });
    } catch (e) {
        thinkingEl.remove();
        appendGuideMessage("assistant", "Помилка з'єднання. Спробуйте ще раз.");
    }
    sendBtn.disabled = false;
}

$("guide-send").addEventListener("click", sendGuideQuestion);
$("guide-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
        e.preventDefault();
        sendGuideQuestion();
    }
});

loadChords();
loadTunings().then(loadTuningForInstrument);