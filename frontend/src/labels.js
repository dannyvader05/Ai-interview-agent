// Display constants shared by several components.

export const LANGUAGES = [
  { id: "python", label: "Python 3" },
  { id: "cpp", label: "C++17" },
  { id: "java", label: "Java 21" },
];

// Judge verdicts → label + colour. The verdict itself always comes from the backend.
export const STATUS = {
  accepted: { label: "Accepted", color: "text-emerald-300 bg-emerald-500/10 border-emerald-500/30" },
  wrong_answer: { label: "Wrong Answer", color: "text-rose-300 bg-rose-500/10 border-rose-500/30" },
  compile_error: { label: "Compile Error", color: "text-rose-300 bg-rose-500/10 border-rose-500/30" },
  runtime_error: { label: "Runtime Error", color: "text-rose-300 bg-rose-500/10 border-rose-500/30" },
  time_limit_exceeded: { label: "Time Limit Exceeded", color: "text-amber-300 bg-amber-500/10 border-amber-500/30" },
  memory_limit_exceeded: { label: "Memory Limit Exceeded", color: "text-amber-300 bg-amber-500/10 border-amber-500/30" },
  internal_error: { label: "Judge Error", color: "text-zinc-300 bg-zinc-800/60 border-zinc-700" },
};

// {"nums": [1,2], "target": 3}  →  nums = [1,2], target = 3
export function formatInput(input) {
  return Object.entries(input)
    .map(([k, v]) => `${k} = ${JSON.stringify(v)}`)
    .join(", ");
}
