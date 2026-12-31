// Voice I/O in the browser (Phase 5.5). No backend audio: speech-to-text uses the
// Web Speech API's SpeechRecognition, text-to-speech uses speechSynthesis.
// The backend only ever sees text, so the agent architecture is unchanged.
import { useCallback, useEffect, useRef, useState } from "react";

const Recognition = typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
const synth = typeof window !== "undefined" ? window.speechSynthesis : null;

export const SPEECH_TO_TEXT_SUPPORTED = Boolean(Recognition);
export const TEXT_TO_SPEECH_SUPPORTED = Boolean(synth);

// End the turn after this much silence once the candidate has started talking.
const SILENCE_MS = 2200;

// --- Text cleanup -----------------------------------------------------------

// Turns an interviewer message into something worth hearing: no code blocks,
// markdown symbols or LaTeX. Pure function, so it's easy to reason about.
export function toSpeech(text) {
  return text
    .replace(/```[\s\S]*?```/g, " I've put the code in the chat. ")
    .replace(/\$\$?([^$]+)\$\$?/g, "$1")             // $O(n)$ → O(n)
    .replace(/\\(?:times|cdot)/g, " times ")
    .replace(/\\log/g, "log")
    .replace(/\\[a-zA-Z]+/g, " ")                    // other LaTeX commands
    .replace(/\bO\(([^()]*(?:\([^()]*\))?[^()]*)\)/g, (_, inner) => `O of ${inner}`)
    .replace(/\^2\b/g, " squared")
    .replace(/\^(\w+)/g, " to the $1")
    .replace(/`([^`]*)`/g, "$1")                      // inline code → plain words
    .replace(/\*\*|__|\*|_|#{1,6}\s|>\s/g, "")       // bold, italics, headings, quotes
    .replace(/^\s*[-•]\s+/gm, "")                    // bullet markers
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")         // [text](link) → text
    .replace(/[{}[\]]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

// Chrome cuts off utterances longer than ~15 s, so speak sentence-sized chunks.
export function splitForSpeech(text, maxLen = 220) {
  const sentences = text.match(/[^.!?]+[.!?]+["')\]]*|[^.!?]+$/g) || [text];
  const chunks = [];
  let current = "";
  for (const sentence of sentences.map((s) => s.trim()).filter(Boolean)) {
    if ((current + " " + sentence).trim().length > maxLen && current) {
      chunks.push(current);
      current = sentence;
    } else {
      current = (current + " " + sentence).trim();
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

function pickVoice() {
  const voices = synth?.getVoices() ?? [];
  const english = voices.filter((v) => v.lang?.startsWith("en"));
  const preferred = ["Google US English", "Samantha", "Natural", "Microsoft Aria", "Daniel"];
  for (const name of preferred) {
    const match = english.find((v) => v.name.includes(name));
    if (match) return match;
  }
  return english[0] ?? null;
}

// --- Speech-to-text ------------------------------------------------------------

// listening / interim transcript / start / stop. `onFinal(text)` fires once per
// turn, after the candidate stops talking (silence) or presses stop.
export function useSpeechRecognition({ onFinal, lang = "en-US" }) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState(null);
  const recRef = useRef(null);
  const onFinalRef = useRef(onFinal);

  useEffect(() => {
    onFinalRef.current = onFinal;
  }, [onFinal]);

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback(() => {
    if (!Recognition || recRef.current) return;
    synth?.cancel(); // never listen while the interviewer is talking (it would hear itself)

    const rec = new Recognition();
    rec.lang = lang;
    rec.interimResults = true;
    rec.continuous = true; // we decide when the turn ends (silence timer), not the browser
    let finalText = "";
    let silenceTimer = null;

    rec.onresult = (event) => {
      let pending = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) finalText += result[0].transcript + " ";
        else pending += result[0].transcript;
      }
      setInterim((finalText + pending).trim());
      clearTimeout(silenceTimer);
      silenceTimer = setTimeout(() => rec.stop(), SILENCE_MS);
    };
    rec.onerror = (event) => {
      // "no-speech" and "aborted" are normal ends of a turn, not errors worth showing.
      if (event.error !== "no-speech" && event.error !== "aborted") {
        setError(event.error === "not-allowed" ? "Microphone access was blocked." : `Speech recognition: ${event.error}`);
      }
    };
    rec.onend = () => {
      clearTimeout(silenceTimer);
      recRef.current = null;
      setListening(false);
      setInterim("");
      const text = finalText.trim();
      if (text) onFinalRef.current?.(text);
    };

    recRef.current = rec;
    setError(null);
    setListening(true);
    rec.start();
  }, [lang]);

  useEffect(() => () => recRef.current?.abort(), []);

  return { supported: SPEECH_TO_TEXT_SUPPORTED, listening, interim, error, start, stop };
}

// --- Text-to-speech --------------------------------------------------------------

export function useSpeechSynthesis() {
  const [speaking, setSpeaking] = useState(false);
  const runId = useRef(0); // a newer speak() or cancel() invalidates older callbacks

  const cancel = useCallback(() => {
    runId.current += 1;
    synth?.cancel();
    setSpeaking(false);
  }, []);

  const speak = useCallback((text, { onEnd } = {}) => {
    const chunks = splitForSpeech(toSpeech(text));
    if (!synth || chunks.length === 0) {
      onEnd?.();
      return;
    }
    synth.cancel();
    const id = ++runId.current;
    const voice = pickVoice();
    setSpeaking(true);
    chunks.forEach((chunk, i) => {
      const utterance = new SpeechSynthesisUtterance(chunk);
      if (voice) utterance.voice = voice;
      utterance.rate = 1.05;
      if (i === chunks.length - 1) {
        utterance.onend = () => {
          if (id !== runId.current) return;
          setSpeaking(false);
          onEnd?.();
        };
      }
      utterance.onerror = () => {
        if (id === runId.current) setSpeaking(false);
      };
      synth.speak(utterance);
    });
  }, []);

  useEffect(() => () => synth?.cancel(), []);

  return { supported: TEXT_TO_SPEECH_SUPPORTED, speaking, speak, cancel };
}
