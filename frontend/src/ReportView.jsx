// Final report from the Performance Evaluator. Every number here is computed by
// deterministic code on the backend (SQL stats + a scoring function), not by the LLM.

import { Brand } from "./Logo";

const COMPONENT_LABELS = {
  correctness: "Correctness",
  problem_solving: "Problem solving",
  complexity: "Efficiency",
  hints: "Independence (hints)",
};

function scoreColor(score) {
  if (score >= 75) return "bg-emerald-500";
  if (score >= 45) return "bg-amber-500";
  return "bg-rose-500";
}

function Bar({ value }) {
  return (
    <div className="h-2 w-full bg-zinc-800 rounded-full overflow-hidden">
      <div className={`h-full ${scoreColor(value)}`} style={{ width: `${Math.max(2, value)}%` }} />
    </div>
  );
}

function formatDuration(seconds) {
  if (seconds == null) return "–";
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function ReportView({ report, onNew }) {
  const { overall_score: overall, questions, topics } = report;

  return (
    <div className="min-h-screen py-10 px-4 bg-[radial-gradient(ellipse_at_top,rgba(16,185,129,0.10),transparent_55%)]">
      <div className="max-w-3xl mx-auto space-y-6">
        <Brand size={32} subtitle="Interview report" />
        <div className="bg-zinc-900/80 border border-zinc-800 rounded-2xl p-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-zinc-100">Overall score</h1>
            <p className="text-sm text-zinc-500 mt-1">
              {questions.length} problem{questions.length === 1 ? "" : "s"}
              {report.difficulty_path.length > 0 && <> · difficulty path: {report.difficulty_path.join(" → ")}</>}
            </p>
            {report.strongest_topic && (
              <p className="text-sm text-zinc-400 mt-2">
                Strongest: <span className="font-medium">{report.strongest_topic.replace("_", " ")}</span>
                {report.weakest_topic && (
                  <> · Needs work: <span className="font-medium">{report.weakest_topic.replace("_", " ")}</span></>
                )}
              </p>
            )}
          </div>
          <div className="text-right">
            <div className="text-4xl font-bold text-zinc-100">{overall ?? "–"}</div>
            <div className="text-xs text-zinc-500">out of 100</div>
          </div>
        </div>

        {topics.length > 0 && (
          <div className="bg-zinc-900/80 border border-zinc-800 rounded-2xl p-6">
            <h2 className="text-sm font-semibold text-zinc-100 mb-3">By topic</h2>
            <div className="space-y-2.5">
              {topics.map((t) => (
                <div key={t.topic} className="grid grid-cols-[140px_1fr_48px] items-center gap-3 text-sm">
                  <span className="text-zinc-300 capitalize">{t.topic.replace("_", " ")}</span>
                  <Bar value={t.score} />
                  <span className="text-right font-medium text-zinc-100">{t.score}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {questions.map((q) => (
          <div key={q.position} className="bg-zinc-900/80 border border-zinc-800 rounded-2xl p-6">
            <div className="flex items-baseline justify-between">
              <h3 className="font-semibold text-zinc-100">
                {q.position}. {q.title}{" "}
                <span className="text-xs font-normal text-zinc-500 capitalize">({q.difficulty})</span>
              </h3>
              <span className="text-lg font-bold text-zinc-100">{q.score}</span>
            </div>
            <p className="text-xs text-zinc-500 mt-1">
              {q.stats.solved ? "Solved" : "Not solved"} · {q.stats.submits} submit{q.stats.submits === 1 ? "" : "s"},{" "}
              {q.stats.runs} run{q.stats.runs === 1 ? "" : "s"} · {q.stats.hints_used} hint{q.stats.hints_used === 1 ? "" : "s"} ·
              time to solve {formatDuration(q.stats.seconds_to_solve)}
            </p>
            <div className="mt-3 space-y-2">
              {Object.entries(COMPONENT_LABELS).map(([key, label]) => (
                <div key={key} className="grid grid-cols-[140px_1fr_48px] items-center gap-3 text-xs">
                  <span className="text-zinc-400">{label}</span>
                  <Bar value={q.components[key] * 100} />
                  <span className="text-right text-zinc-300">{Math.round(q.components[key] * 100)}</span>
                </div>
              ))}
            </div>
          </div>
        ))}

        {questions.length === 0 && (
          <p className="text-center text-sm text-zinc-500">No problems were attempted in this interview.</p>
        )}

        <p className="text-xs text-zinc-500 text-center">
          Code quality and communication aren't scored yet: they need judgement, and scoring here is
          deterministic. The score is normalised over the components shown.
        </p>

        <div className="text-center">
          <button onClick={onNew} className="bg-emerald-500 hover:bg-emerald-400 text-zinc-950 px-5 py-2.5 rounded-xl text-sm font-semibold">
            Start a new interview
          </button>
        </div>
      </div>
    </div>
  );
}
