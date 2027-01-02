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
            <div className="bg-gray-100 px-4 py-2.5 rounded-2xl rounded-bl-sm">
              <span className="text-sm text-gray-400 animate-pulse">Interviewer is typing…</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="px-3 py-3 border-t border-gray-200 bg-white">
        {isEnded ? (
          <div className="text-center text-sm text-gray-500 py-2">
            Interview complete.{" "}
            <button onClick={onReport} className="text-blue-600 hover:underline">
              View your report
            </button>
          </div>
        ) : (
          <div className="flex gap-2 items-end">
            <textarea
              className={`flex-1 border rounded-xl p-2.5 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-300 ${
                voice?.listening ? "border-red-300 bg-red-50 text-gray-600" : "border-gray-300"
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
                    ? "bg-red-600 border-red-600 text-white animate-pulse"
                    : "bg-white border-gray-300 text-gray-700 hover:bg-gray-50"
                }`}
              >
                {voice.listening ? "■ Stop" : "🎤"}
              </button>
            )}
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white px-4 py-2.5 rounded-xl text-sm font-medium"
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
        <span className="text-xs text-gray-500 bg-gray-100 rounded-full px-3 py-1">{msg.content}</span>
      </div>
    );
  }
  // "hint" = a pre-written hint from the Hint agent (not an LLM reply).
  if (msg.role === "hint") {
    return (
      <div className="flex justify-start">
        <div className="max-w-[85%] px-4 py-2.5 rounded-2xl rounded-bl-sm text-sm leading-relaxed whitespace-pre-wrap bg-amber-50 text-amber-900 border border-amber-200">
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
          isUser ? "bg-blue-600 text-white rounded-br-sm" : "bg-gray-100 text-gray-900 rounded-bl-sm"
        } ${msg.error ? "bg-red-50 text-red-700" : ""}`}
      >
        {msg.spoken && <span className="mr-1 opacity-70" title="Spoken (speech-to-text)">🎤</span>}
        {msg.content}
        {msg.sources && (
          <p className="mt-2 pt-2 border-t border-gray-200 text-xs text-gray-500">
            Based on: {msg.sources.map((s) => s.title).join(" · ")}
          </p>
        )}
      </div>
    </div>
  );
}
