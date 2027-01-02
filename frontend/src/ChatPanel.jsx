import { useEffect, useRef } from "react";

// Presentational chat: renders messages and an input box. The draft text lives in
// InterviewRoom, because voice dictation writes into it too.
// `voice` = { supported, listening, interim, onMicClick } from the speech-to-text hook.
export default function ChatPanel({ messages, loading, streaming, isEnded, onSend, onReport, input, setInput, voice }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading, streaming, voice?.interim]);

  function handleSend() {
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    onSend(text);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {messages.map((msg, i) => <Message key={i} msg={msg} />)}

        {streaming && <Message msg={{ role: "ai", content: streaming }} />}

        {loading && !streaming && (
          <div className="flex justify-start">
            <div className="bg-zinc-800/80 px-4 py-2.5 rounded-2xl rounded-bl-sm">
              <span className="text-sm text-zinc-400 animate-pulse">Interviewer is typing…</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="px-3 py-3 border-t border-zinc-800 bg-zinc-900">
        {isEnded ? (
          <div className="text-center text-sm text-zinc-400 py-2">
            Interview complete.{" "}
            <button onClick={onReport} className="text-emerald-400 hover:underline">
              View your report
            </button>
          </div>
        ) : (
          <div className="flex gap-2 items-end">
            <textarea
              className={`flex-1 border rounded-xl p-2.5 text-sm resize-none bg-zinc-950 text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500/60 ${
                voice?.listening ? "border-rose-500/50 bg-rose-500/10 text-zinc-300" : "border-zinc-700"
              }`}
              rows={2}
              value={voice?.listening ? voice.interim : input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                voice?.listening ? "Listening… (pause to finish)" : "Type your answer… (Enter to send, Shift+Enter for newline)"
              }
              disabled={loading}
              readOnly={voice?.listening}
            />
            {voice?.supported && (
              <button
                onClick={voice.onMicClick}
                disabled={loading}
                title={voice.listening ? "Stop listening" : "Speak your answer"}
                aria-label={voice.listening ? "Stop listening" : "Speak your answer"}
                className={`px-3 py-2.5 rounded-xl text-sm font-medium border disabled:opacity-40 ${
                  voice.listening
                    ? "bg-rose-600 border-rose-600 text-white animate-pulse"
                    : "bg-zinc-900 border-zinc-700 text-zinc-300 hover:bg-zinc-800"
                }`}
              >
                {voice.listening ? "■ Stop" : "🎤"}
              </button>
            )}
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-zinc-950 px-4 py-2.5 rounded-xl text-sm font-semibold"
            >
              Send
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function Message({ msg }) {
  // "event" = a system note in the timeline, e.g. "Submitted Python: accepted 5/5".
  if (msg.role === "event") {
    return (
      <div className="flex justify-center">
        <span className="text-xs text-zinc-400 bg-zinc-900 border border-zinc-800 rounded-full px-3 py-1">{msg.content}</span>
      </div>
    );
  }
  // "hint" = a pre-written hint from the Hint agent (not an LLM reply).
  if (msg.role === "hint") {
    return (
      <div className="flex justify-start">
        <div className="max-w-[85%] px-4 py-2.5 rounded-2xl rounded-bl-sm text-sm leading-relaxed whitespace-pre-wrap bg-amber-500/10 text-amber-200 border border-amber-500/30">
          {msg.content}
        </div>
      </div>
    );
  }
  const isUser = msg.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
          msg.error
            ? "bg-rose-500/10 text-rose-300 border border-rose-500/30 rounded-bl-sm"
            : isUser
              ? "bg-emerald-600 text-white rounded-br-sm"
              : "bg-zinc-800/80 text-zinc-100 rounded-bl-sm"
        }`}
      >
        {msg.spoken && <span className="mr-1 opacity-70" title="Spoken (speech-to-text)">🎤</span>}
        {msg.content}
        {msg.sources && (
          <p className="mt-2 pt-2 border-t border-zinc-700 text-xs text-zinc-400">
            Based on: {msg.sources.map((s) => s.title).join(" · ")}
          </p>
        )}
      </div>
    </div>
  );
}
