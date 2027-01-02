import { useEffect, useRef, useState } from "react";
import { endInterview, getHint, getReport, nextProblem, runCode, startInterview, streamMessage, submitCode } from "./api";
import ChatPanel from "./ChatPanel";
import CodeEditor from "./CodeEditor";
import ProblemPanel from "./ProblemPanel";
import ReportView from "./ReportView";
import ResultsPanel from "./ResultsPanel";
import { LANGUAGES, STATUS } from "./labels";
import { SPEECH_TO_TEXT_SUPPORTED, useSpeechRecognition, useSpeechSynthesis } from "./speech";

const STAGE_COLORS = {
  intro: "bg-purple-100 text-purple-800",
  problem: "bg-blue-100 text-blue-800",
  discussion: "bg-yellow-100 text-yellow-800",
  coding: "bg-green-100 text-green-800",
  follow_up: "bg-orange-100 text-orange-800",
  wrap_up: "bg-pink-100 text-pink-800",
  end: "bg-gray-100 text-gray-700",
};

// Owns all interview state: chat history, stage, current problem, code drafts and
// the latest judge result. Child components are presentational.
export default function InterviewRoom({ interview, onEnd }) {
  const [messages, setMessages] = useState([]);
  const [stage, setStage] = useState("intro");
  const [problem, setProblem] = useState(null);
  const [chatLoading, setChatLoading] = useState(false);
  // Difficulty can change after each problem (Difficulty Manager on the backend).
  const [difficulty, setDifficulty] = useState(interview.difficulty);
  const [hintsUsed, setHintsUsed] = useState(0); // on the current problem
  const [solved, setSolved] = useState(false); // current problem accepted on submit
  const [action, setAction] = useState(null); // null | "hint" | "next" | "finish"
  const [report, setReport] = useState(null);
  const [draft, setDraft] = useState("");
  const [streaming, setStreaming] = useState(null); // the reply so far while it streams in

  // Voice mode (Phase 5.5): replies are spoken, the mic re-opens after each reply,
  // and a pause sends the answer. The ref lets async handlers read the current value.
  const [voiceMode, setVoiceMode] = useState(false);
  const voiceRef = useRef(false);
  const tts = useSpeechSynthesis();
  const stt = useSpeechRecognition({ onFinal: handleTranscript });
  const sttRef = useRef(stt);
  useEffect(() => {
    voiceRef.current = voiceMode;
    sttRef.current = stt;
  });

  const [language, setLanguage] = useState(interview.language);
  // Drafts keyed by "problemId:language", so switching language keeps both versions.
  const [drafts, setDrafts] = useState({});
  const [busy, setBusy] = useState(null); // null | "run" | "submit"
  const [result, setResult] = useState(null);
  const [resultKind, setResultKind] = useState(null);

  // React StrictMode runs effects twice in dev; the ref makes sure /start is called once.
  const started = useRef(false);
  // Retrieved notes (RAG) are shown under the first reply that used them, not on every turn.
  const lastKnowledgeKey = useRef(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    setChatLoading(true);
    startInterview(interview.id)
      .then(applyTurn)
      .catch((e) => addMessage({ role: "ai", content: `Couldn't start the interview: ${e.message}`, error: true }))
      .finally(() => setChatLoading(false));
    // One-shot effect: applyTurn only calls state setters, which React keeps stable.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [interview.id]);

  function addMessage(msg) {
    setMessages((prev) => [...prev, msg]);
  }

  // In voice mode: read a message aloud, then open the mic for the answer.
  function speakAndListen(text, stage) {
    if (!voiceRef.current) return;
    tts.speak(text, {
      onEnd: () => {
        if (voiceRef.current && stage !== "end") sttRef.current.start();
      },
    });
  }

  // A finished spoken turn: in voice mode it's sent, otherwise it's dictation into the box.
  function handleTranscript(text) {
    if (voiceRef.current) handleSend(text, true);
    else setDraft((prev) => (prev ? `${prev} ${text}` : text));
  }

  function handleMicClick() {
    if (stt.listening) {
      stt.stop();
    } else {
      tts.cancel(); // barge-in: talking over the interviewer stops it
      stt.start();
    }
  }

  function toggleVoiceMode() {
    const on = !voiceMode;
    setVoiceMode(on);
    voiceRef.current = on;
    if (on) {
      if (!chatLoading) stt.start();
    } else {
      tts.cancel();
      stt.stop();
    }
  }

  // Every interviewer turn returns { reply, stage, difficulty, problem, knowledge }.
  function applyTurn(data) {
    speakAndListen(data.reply, data.stage);
    const fresh = data.knowledge && data.knowledge.key !== lastKnowledgeKey.current;
    if (fresh) lastKnowledgeKey.current = data.knowledge.key;
    addMessage({ role: "ai", content: data.reply, sources: fresh ? data.knowledge.sources : undefined });
    setStage(data.stage);
    if (data.difficulty) setDifficulty(data.difficulty);
    if (data.problem) {
      setProblem((prev) => (prev?.id === data.problem.id ? prev : data.problem));
    }
  }

  // A new problem (or none left) starts with a clean slate.
  function resetForNewProblem(next) {
    setProblem(next);
    setHintsUsed(0);
    setSolved(false);
    setResult(null);
    setResultKind(null);
  }

  async function handleHint() {
    setAction("hint");
    try {
      const hint = await getHint(interview.id);
      setHintsUsed(hint.level);
      addMessage({ role: "hint", content: `Hint ${hint.level}/${hint.total}: ${hint.text}` });
      speakAndListen(`Hint ${hint.level}. ${hint.text}`, stage);
    } catch (e) {
      addMessage({ role: "event", content: e.message });
    } finally {
      setAction(null);
    }
  }

  async function handleNext() {
    if (!solved && !window.confirm("Move on without solving this problem? It will be scored as it stands.")) return;
    setAction("next");
    setChatLoading(true);
    try {
      const data = await nextProblem(interview.id, voiceRef.current);
      addMessage({
        role: "event",
        content: `${data.finished.title}: ${data.finished.score}/100 · next difficulty: ${data.difficulty}`,
      });
      resetForNewProblem(data.problem);
      applyTurn(data);
    } catch (e) {
      addMessage({ role: "event", content: e.message });
    } finally {
      setAction(null);
      setChatLoading(false);
    }
  }

  async function handleFinish() {
    if (!isEnded && !window.confirm("Finish the interview and see your report?")) return;
    tts.cancel();
    stt.stop();
    setAction("finish");
    try {
      setReport(await endInterview(interview.id));
    } catch (e) {
      addMessage({ role: "event", content: e.message });
    } finally {
      setAction(null);
    }
  }

  async function handleViewReport() {
    try {
      setReport(await getReport(interview.id));
    } catch (e) {
      addMessage({ role: "event", content: e.message });
    }
  }

  async function handleSend(text, spoken = false) {
    addMessage({ role: "user", content: text, spoken });
    setDraft("");
    setChatLoading(true);
    try {
      // Tokens render as they arrive; the finished turn then replaces the streaming bubble.
      const data = await streamMessage(interview.id, text, spoken, (token) =>
        setStreaming((prev) => (prev ?? "") + token),
      );
      setStreaming(null);
      applyTurn(data);
    } catch (e) {
      setStreaming(null);
      addMessage({ role: "ai", content: `Error: ${e.message}`, error: true });
    } finally {
      setChatLoading(false);
    }
  }

  const draftKey = problem ? `${problem.id}:${language}` : null;
  const code = problem ? (drafts[draftKey] ?? problem.starter_code?.[language] ?? "") : "";

  function setCode(value) {
    setDrafts((prev) => ({ ...prev, [draftKey]: value }));
  }

  async function handleRun() {
    setBusy("run");
    setResultKind("run");
    try {
      const data = await runCode(interview.id, language, code);
      setResult(data.result);
    } catch (e) {
      setResult(errorResult(e));
    } finally {
      setBusy(null);
    }
  }

  async function handleSubmit() {
    setBusy("submit");
    setResultKind("submit");
    setChatLoading(true);
    try {
      const data = await submitCode(interview.id, language, code, voiceRef.current);
      setResult(data.result);
      const label = LANGUAGES.find((l) => l.id === language)?.label ?? language;
      const status = STATUS[data.result.status]?.label ?? data.result.status;
      addMessage({ role: "event", content: `Submitted ${label}: ${status} (${data.result.passed}/${data.result.total})` });
      if (data.result.status === "accepted") setSolved(true);
      applyTurn(data);
    } catch (e) {
      setResult(errorResult(e));
    } finally {
      setBusy(null);
      setChatLoading(false);
    }
  }

  const isEnded = stage === "end";
  const anyBusy = chatLoading || busy !== null || action !== null;

  if (report) {
    return <ReportView report={report} onNew={onEnd} />;
  }

  const header = (
    <div className="flex items-center justify-between px-5 py-2.5 border-b border-gray-200 bg-white">
      <div>
        <h1 className="text-base font-semibold text-gray-900">AI Interview</h1>
        <p className="text-xs text-gray-500">
          {interview.language} · {difficulty} · {interview.duration} min
        </p>
      </div>
      <div className="flex items-center gap-3">
        {tts.speaking && (
          <button onClick={tts.cancel} className="text-xs text-blue-700 animate-pulse" title="Stop speaking">
            🔊 Speaking… stop
          </button>
        )}
        {stt.error && <span className="text-xs text-red-600">{stt.error}</span>}
        <button
          onClick={toggleVoiceMode}
          disabled={!SPEECH_TO_TEXT_SUPPORTED || isEnded}
          title={
            SPEECH_TO_TEXT_SUPPORTED
              ? "Talk to the interviewer: replies are read aloud, a pause sends your answer"
              : "Voice needs Chrome, Edge or Safari"
          }
          className={`text-sm px-3 py-1 rounded-md border disabled:opacity-40 ${
            voiceMode ? "bg-blue-600 border-blue-600 text-white" : "border-gray-300 hover:bg-gray-50"
          }`}
        >
          {voiceMode ? "🎙 Voice on" : "🎙 Voice off"}
        </button>
        <span className={`text-xs font-medium px-3 py-1 rounded-full capitalize ${STAGE_COLORS[stage] || "bg-gray-100"}`}>
          {stage.replace("_", " ")}
        </span>
        {problem && !isEnded && (
          <button
            onClick={handleNext}
            disabled={anyBusy}
            className="text-sm px-3 py-1 rounded-md border border-gray-300 hover:bg-gray-50 disabled:opacity-40"
            title="Score this problem and get the next one"
          >
            {action === "next" ? "Loading…" : "Next problem →"}
          </button>
        )}
        <button
          onClick={handleFinish}
          disabled={anyBusy}
          className="text-sm px-3 py-1 rounded-md bg-gray-900 text-white hover:bg-gray-700 disabled:opacity-40"
        >
          {action === "finish" ? "Scoring…" : isEnded ? "View report" : "Finish"}
        </button>
      </div>
    </div>
  );

  const chat = (
    <ChatPanel
      messages={messages}
      loading={chatLoading}
      streaming={streaming}
      isEnded={isEnded}
      onSend={handleSend}
      onReport={handleViewReport}
      input={draft}
      setInput={setDraft}
      voice={{ supported: stt.supported, listening: stt.listening, interim: stt.interim, onMicClick: handleMicClick }}
    />
  );

  // Before a problem is on the table, the chat gets the whole screen.
  if (!problem) {
    return (
      <div className="flex flex-col h-screen bg-white">
        {header}
        <div className="flex-1 min-h-0 w-full max-w-3xl mx-auto">{chat}</div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen bg-white">
      {header}
      <div className="flex-1 min-h-0 flex">
        {/* Left: problem statement on top, chat below */}
        <div className="w-[42%] min-w-[340px] flex flex-col border-r border-gray-200">
          <div className="max-h-[45%] overflow-y-auto border-b border-gray-200">
            <ProblemPanel
              problem={problem}
              hintsUsed={hintsUsed}
              onHint={handleHint}
              hintBusy={action === "hint"}
              hintDisabled={solved || isEnded || anyBusy}
            />
          </div>
          <div className="flex-1 min-h-0">{chat}</div>
        </div>

        {/* Right: editor on top, judge results below */}
        <div className="flex-1 min-w-0 flex flex-col">
          {problem.executable ? (
            <>
              <div className="flex-1 min-h-0">
                <CodeEditor
                  language={language}
                  code={code}
                  onLanguageChange={setLanguage}
                  onCodeChange={setCode}
                  onRun={handleRun}
                  onSubmit={handleSubmit}
                  onReset={() => setCode(problem.starter_code[language])}
                  busy={busy}
                  disabled={isEnded}
                />
              </div>
              <div className="h-[38%] overflow-y-auto border-t border-gray-200">
                <ResultsPanel result={result} kind={resultKind} busy={busy} />
              </div>
            </>
          ) : (
            <div className="m-auto text-sm text-gray-400">This problem is discussion-only (no runnable tests).</div>
          )}
        </div>
      </div>
    </div>
  );
}

// Shape a request failure like a judge result so ResultsPanel can show it.
function errorResult(e) {
  return { status: "internal_error", passed: 0, total: 0, tests: [], error: e.message, stdout: "" };
}
