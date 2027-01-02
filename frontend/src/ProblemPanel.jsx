import { formatInput } from "./labels";

const DIFFICULTY_COLORS = {
  easy: "bg-emerald-500/15 text-emerald-300",
  medium: "bg-amber-500/15 text-amber-300",
  hard: "bg-rose-500/15 text-rose-300",
};

// Shows the problem statement and the sample tests. Hidden tests never reach the
// browser: the backend's public view strips them. Hints arrive one at a time via onHint.
export default function ProblemPanel({ problem, hintsUsed, onHint, hintBusy, hintDisabled }) {
  const hintsLeft = problem.hints_available - hintsUsed;
  return (
    <div className="px-5 py-4 space-y-3 text-sm text-zinc-300">
      <div className="flex items-center gap-2">
        <h2 className="text-base font-semibold text-zinc-100">{problem.title}</h2>
        <span className={`text-xs px-2 py-0.5 rounded-full capitalize ${DIFFICULTY_COLORS[problem.difficulty] || "bg-zinc-800"}`}>
          {problem.difficulty}
        </span>
        {problem.hints_available > 0 && (
          <button
            onClick={onHint}
            disabled={hintDisabled || hintBusy || hintsLeft <= 0}
            className="ml-auto text-xs px-2.5 py-1 rounded-md border border-amber-500/40 text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 disabled:opacity-40"
            title="Each hint lowers your score for this problem"
          >
            {hintBusy ? "…" : hintsLeft > 0 ? `Hint (${hintsUsed}/${problem.hints_available})` : "No hints left"}
          </button>
        )}
      </div>

      <p className="leading-relaxed whitespace-pre-wrap">{problem.description}</p>

      {problem.examples.map((ex, i) => (
        <div key={i}>
          <p className="font-medium text-zinc-100 mb-1">Example {i + 1}</p>
          <pre className="bg-zinc-950 border border-zinc-800 rounded-lg p-2.5 text-xs text-zinc-200 overflow-x-auto">
            <span className="text-zinc-500">Input: </span>
            {formatInput(ex.input)}
            {"\n"}
            <span className="text-zinc-500">Output: </span>
            {JSON.stringify(ex.output)}
          </pre>
        </div>
      ))}

      {problem.constraints && (
        <div>
          <p className="font-medium text-zinc-100 mb-1">Constraints</p>
          <p className="font-mono text-xs text-zinc-400">{problem.constraints}</p>
        </div>
      )}
    </div>
  );
}
