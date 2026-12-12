import { useState, useEffect, useRef } from "react";
import { startInterview, sendMessage } from "./api";

const STAGE_COLORS = {
  intro: "bg-purple-100 text-purple-800",
  problem: "bg-blue-100 text-blue-800",
  discussion: "bg-yellow-100 text-yellow-800",
  coding: "bg-green-100 text-green-800",
  follow_up: "bg-orange-100 text-orange-800",
  wrap_up: "bg-pink-100 text-pink-800",
  end: "bg-gray-100 text-gray-700",
};

export default function InterviewChat({ interview, onEnd }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("intro");
  const bottomRef = useRef(null);

  // Auto-start: fetch the interviewer's opening message on mount
  useEffect(() => {
    async function init() {
      setLoading(true);
      try {
        const data = await startInterview(interview.id);
        setMessages([{ role: "ai", content: data.reply }]);
        setStage(data.stage);
      } catch (e) {
        setMessages([{ role: "ai", content: "Failed to start interview. Check the backend." }]);
      } finally {
        setLoading(false);
      }
    }
    init();
  }, [interview.id]);

  // Scroll to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend() {
    if (!input.trim() || loading) return;
    const text = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setLoading(true);
    try {
      const data = await sendMessage(interview.id, text);
      setMessages((prev) => [...prev, { role: "ai", content: data.reply }]);
      setStage(data.stage);
    } catch (e) {
      setMessages((prev) => [...prev, { role: "ai", content: "Error — check the backend." }]);
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  const isEnded = stage === "end";

  return (
    <div className="flex flex-col h-screen bg-white">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-3 border-b shadow-sm">
        <div>
          <h1 className="text-lg font-semibold">AI Interview</h1>
          <p className="text-xs text-gray-500">
            {interview.language} · {interview.difficulty} · {interview.duration} min
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`text-xs font-medium px-3 py-1 rounded-full capitalize ${STAGE_COLORS[stage] || "bg-gray-100"}`}>
            {stage.replace("_", " ")}
          </span>
          <button
            onClick={onEnd}
            className="text-sm text-gray-400 hover:text-gray-600"
          >
            ✕ End
          </button>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-4">
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-xl px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
                msg.role === "user"
                  ? "bg-blue-500 text-white rounded-br-sm"
                  : "bg-gray-100 text-gray-900 rounded-bl-sm"
              }`}
            >
              {msg.content}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 px-4 py-3 rounded-2xl rounded-bl-sm">
              <span className="text-sm text-gray-400 animate-pulse">Interviewer is typing…</span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t bg-white">
        {isEnded ? (
          <div className="text-center text-sm text-gray-400 py-2">
            Interview complete.{" "}
            <button onClick={onEnd} className="text-blue-500 hover:underline">
              Start a new one
            </button>
          </div>
        ) : (
          <div className="flex gap-2 items-end">
            <textarea
              className="flex-1 border rounded-xl p-3 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-300"
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type your answer… (Enter to send, Shift+Enter for newline)"
              disabled={loading}
            />
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="bg-blue-500 hover:bg-blue-600 disabled:opacity-40 text-white px-5 py-3 rounded-xl text-sm font-medium transition-colors"
            >
              Send
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
