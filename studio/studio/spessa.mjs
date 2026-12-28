// Offline renderer for the single-track, constant-tempo MIDI produced by stem_midi.
import { readFileSync, writeFileSync } from "node:fs";
import { AudioFiles, BasicMIDI, MIDIUtils, SoundBankLoader, SpessaLog, SpessaSynthProcessor } from "spessasynth_core";

const [font, input, output, rate] = process.argv.slice(2);
const sampleRate = Number(rate);
SpessaLog.setLogLevel(false, true, false);

const synth = new SpessaSynthProcessor(sampleRate, { effectsEnabled: false, eventsEnabled: false });
synth.soundBankManager.addSoundBank(SoundBankLoader.fromArrayBuffer(readFileSync(font).buffer), "main");
await synth.ready;
synth.processMessage(MIDIUtils.reset(0, "gs"));
synth.setSystemParameter("autoAllocateVoices", true);
synth.setSystemParameter("gain", 0.5);

// Small MIDI files may share a Node buffer pool. Pass only the file bytes.
const midi = BasicMIDI.fromArrayBuffer(Uint8Array.from(readFileSync(input)).buffer);
const events = midi.tracks[0].events;
const frame = event => Math.round(event.ticks * sampleRate / (2 * midi.timeDivision));
// Use End of Track, including the release tail beyond the last note.
const length = frame(events.at(-1));
const left = new Float32Array(length);
const right = new Float32Array(length);
let pos = 0;
for (const event of events) {
    const end = frame(event);
    while (pos < end) {
        const count = Math.min(128, end - pos);
        synth.process(left, right, pos, count);
        pos += count;
    }
    if (event.statusByte < 0x80) continue; // tempo and end-of-track meta events
    synth.processMessage(event);
    if ((event.statusByte & 0xf0) === 0xc0) {
        // Reject fallback to a neighboring bank or the base GM instrument.
        const { patch, preset } = synth.midiChannels[event.statusByte & 15];
        if (!preset || preset.bankMSB !== patch.bankMSB || preset.program !== patch.program ||
            preset.isGMGSDrum !== patch.isGMGSDrum) {
            throw new Error(`Missing GS preset in ${input}: ${JSON.stringify(patch)}`);
        }
        console.log(`${preset.isGMGSDrum ? 128 : preset.bankMSB}:${preset.program} ${preset.name}`);
    }
}
const wav = AudioFiles.writeWAV([left, right], sampleRate, { format: "f32le", normalizeAudio: false });
writeFileSync(output, new Uint8Array(wav));
