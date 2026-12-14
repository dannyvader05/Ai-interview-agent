// Display constants shared by several components.

export const LANGUAGES = [
  { id: "python", label: "Python 3" },
  { id: "cpp", label: "C++17" },
  { id: "java", label: "Java 21" },
];

// Judge verdicts → label + colour. The verdict itself always comes from the backend.
export const STATUS = {
  accepted: { label: "Accepted", color: "text-green-700 bg-green-50 border-green-200" },
  wrong_answer: { label: "Wrong Answer", color: "text-red-700 bg-red-50 border-red-200" },
  compile_error: { label: "Compile Error", color: "text-red-700 bg-red-50 border-red-200" },
  runtime_error: { label: "Runtime Error", color: "text-red-700 bg-red-50 border-red-200" },
  time_limit_exceeded: { label: "Time Limit Exceeded", color: "text-orange-700 bg-orange-50 border-orange-200" },
  memory_limit_exceeded: { label: "Memory Limit Exceeded", color: "text-orange-700 bg-orange-50 border-orange-200" },
  internal_error: { label: "Judge Error", color: "text-gray-700 bg-gray-50 border-gray-200" },
};

// {"nums": [1,2], "target": 3}  →  nums = [1,2], target = 3
export function formatInput(input) {
  return Object.entries(input)
    .map(([k, v]) => `${k} = ${JSON.stringify(v)}`)
    .join(", ");
}
