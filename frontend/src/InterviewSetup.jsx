import { useEffect, useState } from "react";
import { createInterview, getProfile } from "./api";
import { Brand } from "./Logo";
import ProfileCard from "./ProfileCard";

// The frontend has no users yet; every interview belongs to user 1.
const USER_ID = 1;

const ALL_TOPICS = [
  "arrays", "hashing", "strings", "stack", "linked_list", "trees", "graphs", "bfs", "dfs",
  "dynamic_programming", "binary_search", "sorting", "two_pointers", "topological_sort", "design",
];

const LANGUAGE_OPTIONS = [
  { id: "python", label: "Python" },
  { id: "cpp", label: "C++" },
  { id: "java", label: "Java" },
];

const DIFFICULTY_OPTIONS = [
  { id: "easy", label: "Easy" },
  { id: "medium", label: "Medium" },
  { id: "hard", label: "Hard" },
];

const DURATIONS = [15, 30, 45, 60];

// A row of buttons where exactly one is selected (nicer than a <select> for 3–4 options).
function Segmented({ options, value, onChange }) {
  return (
    <div className="grid grid-flow-col auto-cols-fr gap-1 p-1 rounded-xl bg-zinc-950 border border-zinc-800">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          onClick={() => onChange(o.id)}
          className={`py-1.5 rounded-lg text-sm transition-colors ${
            value === o.id ? "bg-zinc-800 text-zinc-100 shadow-sm" : "text-zinc-400 hover:text-zinc-200"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Field({ label, children }) {
  return (
    <div className="mb-5">
      <p className="text-xs font-medium uppercase tracking-wide text-zinc-500 mb-2">{label}</p>
      {children}
    </div>
  );
}

export default function InterviewSetup({ onStart }) {
  const [language, setLanguage] = useState("python");
  const [difficulty, setDifficulty] = useState("easy");
  const [duration, setDuration] = useState(30);
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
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
    setError(null);
    try {
      const interview = await createInterview({ user_id: USER_ID, language, difficulty, duration, topics });
      onStart(interview);
    } catch (e) {
      setError(`Couldn't create the interview: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-[radial-gradient(ellipse_at_top,rgba(16,185,129,0.12),transparent_60%)]">
      <div className="w-full max-w-lg">
        <div className="mb-6 flex flex-col items-center text-center">
          <Brand size={40} />
          <p className="mt-3 text-sm text-zinc-400 max-w-sm">
            Practice coding interviews with an AI interviewer. Your code runs against real tests.
          </p>
        </div>

        <div className="bg-zinc-900/80 border border-zinc-800 rounded-2xl p-7 shadow-xl shadow-black/30">
          <ProfileCard
            profile={profile}
            onPracticeWeak={() => setTopics(profile.weak_topics.filter((t) => ALL_TOPICS.includes(t)))}
          />

          <Field label="Language">
            <Segmented options={LANGUAGE_OPTIONS} value={language} onChange={setLanguage} />
          </Field>

          <Field label="Starting difficulty">
            <Segmented options={DIFFICULTY_OPTIONS} value={difficulty} onChange={setDifficulty} />
          </Field>

          <Field label="Duration">
            <Segmented
              options={DURATIONS.map((d) => ({ id: d, label: `${d} min` }))}
              value={duration}
              onChange={setDuration}
            />
          </Field>

          <Field label={`Topics ${topics.length ? `(${topics.length})` : "(optional)"}`}>
            <div className="flex flex-wrap gap-1.5">
              {ALL_TOPICS.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => toggleTopic(t)}
                  className={`px-3 py-1 rounded-full text-xs border transition-colors ${
                    topics.includes(t)
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/50"
                      : "bg-transparent text-zinc-400 border-zinc-700 hover:border-zinc-500 hover:text-zinc-200"
                  }`}
                >
                  {t.replace(/_/g, " ")}
                </button>
              ))}
            </div>
          </Field>

          {error && <p className="mb-4 text-sm text-red-400">{error}</p>}

          <button
            onClick={handleStart}
            disabled={loading}
            className="w-full bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 py-2.5 rounded-xl font-semibold transition-colors"
          >
            {loading ? "Starting…" : "Start interview"}
          </button>
        </div>
      </div>
    </div>
  );
}
