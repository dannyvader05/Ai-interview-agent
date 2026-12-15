import { formatInput } from "./labels";

const DIFFICULTY_COLORS = {
  easy: "bg-green-100 text-green-800",
  medium: "bg-yellow-100 text-yellow-800",
  hard: "bg-red-100 text-red-800",
};

// Shows the problem statement and the sample tests. Hidden tests never reach the
// browser: the backend's public view strips them. Hints arrive one at a time via onHint.
export default function ProblemPanel({ problem, hintsUsed, onHint, hintBusy, hintDisabled }) {
  const hintsLeft = problem.hints_available - hintsUsed;
  return (
    <div className="px-5 py-4 space-y-3 text-sm text-gray-800">
      <div className="flex items-center gap-2">
        <h2 className="text-base font-semibold text-gray-900">{problem.title}</h2>
        <span className={`text-xs px-2 py-0.5 rounded-full capitalize ${DIFFICULTY_COLORS[problem.difficulty] || "bg-gray-100"}`}>
          {problem.difficulty}
        </span>
        {problem.hints_available > 0 && (
          <button
            onClick={onHint}
            disabled={hintDisabled || hintBusy || hintsLeft <= 0}
            className="ml-auto text-xs px-2.5 py-1 rounded-md border border-amber-300 text-amber-800 bg-amber-50 hover:bg-amber-100 disabled:opacity-40"
            title="Each hint lowers your score for this problem"
          >
            {hintBusy ? "…" : hintsLeft > 0 ? `Hint (${hintsUsed}/${problem.hints_available})` : "No hints left"}
          </button>
        )}
      </div>

      <p className="leading-relaxed whitespace-pre-wrap">{problem.description}</p>

      {problem.examples.map((ex, i) => (
        <div key={i}>
          <p className="font-medium text-gray-900 mb-1">Example {i + 1}</p>
          <pre className="bg-gray-50 border border-gray-200 rounded-lg p-2.5 text-xs overflow-x-auto">
            <span className="text-gray-500">Input: </span>
            {formatInput(ex.input)}
            {"\n"}
            <span className="text-gray-500">Output: </span>
            {JSON.stringify(ex.output)}
          </pre>
        </div>
      ))}

      {problem.constraints && (
        <div>
          <p className="font-medium text-gray-900 mb-1">Constraints</p>
          <p className="font-mono text-xs text-gray-600">{problem.constraints}</p>
        </div>
      )}
    </div>
  );
}
