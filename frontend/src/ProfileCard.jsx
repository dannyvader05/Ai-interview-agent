// "What the system remembers about you": long-term memory from past interviews.
// All of it is computed with SQL on the backend (GET /users/{id}/profile).

function label(topic) {
  return topic.replace(/_/g, " ");
}

export default function ProfileCard({ profile, onPracticeWeak }) {
  if (!profile || profile.topics.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-gray-300 p-4 mb-6 text-sm text-gray-500">
        No history yet. After your first interview, your weak and strong topics show up here
        and shape the next one.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-gray-50 p-4 mb-6 text-sm space-y-2">
      <div className="flex items-baseline justify-between">
        <p className="font-medium text-gray-900">Your history</p>
        <p className="text-xs text-gray-500">{profile.interviews} interview{profile.interviews === 1 ? "" : "s"}</p>
      </div>
      {profile.strong_topics.length > 0 && (
        <p className="text-gray-700">
          <span className="text-green-700 font-medium">Strong:</span> {profile.strong_topics.map(label).join(", ")}
        </p>
      )}
      {profile.weak_topics.length > 0 && (
        <p className="text-gray-700">
          <span className="text-red-700 font-medium">Needs work:</span> {profile.weak_topics.map(label).join(", ")}
        </p>
      )}
      {profile.mistakes.length > 0 && (
        <p className="text-gray-700">
          <span className="font-medium">Common mistakes:</span>{" "}
          {profile.mistakes.map((m) => `${m.label} (${m.count})`).join(" · ")}
        </p>
      )}
      {profile.weak_topics.length > 0 && (
        <button onClick={onPracticeWeak} className="text-xs text-blue-600 hover:underline">
          Practice my weak topics →
        </button>
      )}
    </div>
  );
}
