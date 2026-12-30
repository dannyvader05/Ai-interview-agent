import { useEffect, useState } from "react";
import { createInterview, getProfile } from "./api";
import ProfileCard from "./ProfileCard";

// The frontend has no users yet; every interview belongs to user 1.
const USER_ID = 1;

const ALL_TOPICS = [
  "arrays", "hashing", "strings", "stack", "linked_list", "trees", "graphs", "bfs", "dfs",
  "dynamic_programming", "binary_search", "sorting", "two_pointers", "topological_sort", "design",
];

export default function InterviewSetup({ onStart }) {
  const [language, setLanguage] = useState("python");
  const [difficulty, setDifficulty] = useState("easy");
  const [duration, setDuration] = useState(30);
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(false);
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    // Best effort: the form works without a profile.
    getProfile(USER_ID).then(setProfile).catch(() => setProfile(null));
  }, []);

  function toggleTopic(topic) {
    setTopics((prev) =>
      prev.includes(topic) ? prev.filter((t) => t !== topic) : [...prev, topic]
    );
  }

  async function handleStart() {
    setLoading(true);
    const interview = await createInterview({ user_id: USER_ID, language, difficulty, duration, topics });
    setLoading(false);
    onStart(interview);
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-6">
      <div className="bg-white rounded-2xl shadow-sm border p-8 w-full max-w-md">
        <h1 className="text-2xl font-bold mb-1">Start Interview</h1>
        <p className="text-sm text-gray-500 mb-6">Configure your session and begin</p>

        <ProfileCard
          profile={profile}
          onPracticeWeak={() => setTopics(profile.weak_topics.filter((t) => ALL_TOPICS.includes(t)))}
        />

        <label className="block text-sm font-medium mb-1">Language</label>
        <select
          className="border rounded-lg p-2 w-full mb-4 text-sm"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          <option value="python">Python</option>
          <option value="cpp">C++</option>
          <option value="java">Java</option>
        </select>

        <label className="block text-sm font-medium mb-1">Difficulty</label>
        <select
          className="border rounded-lg p-2 w-full mb-4 text-sm"
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
        >
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>

        <label className="block text-sm font-medium mb-1">Duration (minutes)</label>
        <input
          type="number"
          className="border rounded-lg p-2 w-full mb-4 text-sm"
          value={duration}
          onChange={(e) => setDuration(Number(e.target.value))}
        />

        <label className="block text-sm font-medium mb-2">Topics (optional)</label>
        <div className="flex flex-wrap gap-2 mb-6">
          {ALL_TOPICS.map((t) => (
            <button
              key={t}
              onClick={() => toggleTopic(t)}
              className={`px-3 py-1 rounded-full text-xs border transition-colors ${
                topics.includes(t)
                  ? "bg-blue-500 text-white border-blue-500"
                  : "bg-white text-gray-600 border-gray-300 hover:border-blue-400"
              }`}
            >
              {t.replace(/_/g, " ")}
            </button>
          ))}
        </div>

        <button
          onClick={handleStart}
          disabled={loading}
          className="w-full bg-blue-500 hover:bg-blue-600 disabled:opacity-50 text-white py-2.5 rounded-xl font-medium transition-colors"
        >
          {loading ? "Starting…" : "Start Interview"}
        </button>
      </div>
    </div>
  );
}
