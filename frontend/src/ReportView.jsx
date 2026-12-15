// Final report from the Performance Evaluator. Every number here is computed by
// deterministic code on the backend (SQL stats + a scoring function), not by the LLM.

const COMPONENT_LABELS = {
  correctness: "Correctness",
  problem_solving: "Problem solving",
  complexity: "Efficiency",
  hints: "Independence (hints)",
};

function scoreColor(score) {
  if (score >= 75) return "bg-green-500";
  if (score >= 45) return "bg-yellow-500";
  return "bg-red-500";
}

function Bar({ value }) {
  return (
    <div className="h-2 w-full bg-gray-100 rounded-full overflow-hidden">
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
    <div className="min-h-screen bg-gray-50 py-10 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="bg-white border border-gray-200 rounded-2xl p-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-gray-900">Interview report</h1>
            <p className="text-sm text-gray-500 mt-1">
              {questions.length} problem{questions.length === 1 ? "" : "s"}
              {report.difficulty_path.length > 0 && <> · difficulty path: {report.difficulty_path.join(" → ")}</>}
            </p>
            {report.strongest_topic && (
              <p className="text-sm text-gray-600 mt-2">
                Strongest: <span className="font-medium">{report.strongest_topic.replace("_", " ")}</span>
                {report.weakest_topic && (
                  <> · Needs work: <span className="font-medium">{report.weakest_topic.replace("_", " ")}</span></>
                )}
              </p>
            )}
          </div>
          <div className="text-right">
            <div className="text-4xl font-bold text-gray-900">{overall ?? "–"}</div>
            <div className="text-xs text-gray-500">out of 100</div>
          </div>
        </div>

        {topics.length > 0 && (
          <div className="bg-white border border-gray-200 rounded-2xl p-6">
            <h2 className="text-sm font-semibold text-gray-900 mb-3">By topic</h2>
            <div className="space-y-2.5">
              {topics.map((t) => (
                <div key={t.topic} className="grid grid-cols-[140px_1fr_48px] items-center gap-3 text-sm">
                  <span className="text-gray-700 capitalize">{t.topic.replace("_", " ")}</span>
                  <Bar value={t.score} />
                  <span className="text-right font-medium text-gray-900">{t.score}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {questions.map((q) => (
          <div key={q.position} className="bg-white border border-gray-200 rounded-2xl p-6">
            <div className="flex items-baseline justify-between">
              <h3 className="font-semibold text-gray-900">
                {q.position}. {q.title}{" "}
                <span className="text-xs font-normal text-gray-500 capitalize">({q.difficulty})</span>
              </h3>
              <span className="text-lg font-bold text-gray-900">{q.score}</span>
            </div>
            <p className="text-xs text-gray-500 mt-1">
              {q.stats.solved ? "Solved" : "Not solved"} · {q.stats.submits} submit{q.stats.submits === 1 ? "" : "s"},{" "}
              {q.stats.runs} run{q.stats.runs === 1 ? "" : "s"} · {q.stats.hints_used} hint{q.stats.hints_used === 1 ? "" : "s"} ·
              time to solve {formatDuration(q.stats.seconds_to_solve)}
            </p>
            <div className="mt-3 space-y-2">
              {Object.entries(COMPONENT_LABELS).map(([key, label]) => (
                <div key={key} className="grid grid-cols-[140px_1fr_48px] items-center gap-3 text-xs">
                  <span className="text-gray-600">{label}</span>
                  <Bar value={q.components[key] * 100} />
                  <span className="text-right text-gray-700">{Math.round(q.components[key] * 100)}</span>
                </div>
              ))}
            </div>
          </div>
        ))}

        {questions.length === 0 && (
          <p className="text-center text-sm text-gray-500">No problems were attempted in this interview.</p>
        )}

        <p className="text-xs text-gray-400 text-center">
          Code quality and communication aren't scored yet: they need judgement, and scoring here is
          deterministic. The score is normalised over the components shown.
        </p>

        <div className="text-center">
          <button onClick={onNew} className="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-xl text-sm font-medium">
            Start a new interview
          </button>
        </div>
      </div>
    </div>
  );
}
