import { useState } from "react";
import { createInterview } from "./api";

export default function InterviewSetup() {
  const [language, setLanguage] = useState("python");
  const [difficulty, setDifficulty] = useState("easy");
  const [duration, setDuration] = useState(30);
  const [result, setResult] = useState(null);

  async function handleStart() {
    const interview = await createInterview({
      user_id: 1,
      language,
      difficulty,
      duration,
    });
    setResult(interview);
  }

  return (
    <div className="p-6 max-w-md mx-auto">
      <h1 className="text-2xl font-bold mb-4">Start Interview</h1>

      <label className="block mb-2">Language</label>
      <select className="border p-2 w-full mb-4" value={language} onChange={(e) => setLanguage(e.target.value)}>
        <option value="python">Python</option>
        <option value="cpp">C++</option>
        <option value="java">Java</option>
      </select>

      <label className="block mb-2">Difficulty</label>
      <select className="border p-2 w-full mb-4" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
        <option value="easy">Easy</option>
        <option value="medium">Medium</option>
        <option value="hard">Hard</option>
      </select>

      <label className="block mb-2">Duration (minutes)</label>
      <input
        type="number"
        className="border p-2 w-full mb-4"
        value={duration}
        onChange={(e) => setDuration(Number(e.target.value))}
      />

      <button onClick={handleStart} className="bg-blue-500 text-white px-4 py-2 rounded">
        Start Interview
      </button>

      {result && (
        <pre className="mt-4 bg-gray-100 p-2 text-sm">{JSON.stringify(result, null, 2)}</pre>
      )}
    </div>
  );
}