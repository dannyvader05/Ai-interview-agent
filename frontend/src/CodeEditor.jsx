import Editor from "@monaco-editor/react";
import { LANGUAGES } from "./labels";

// Monaco editor + toolbar. `busy` is null, "run" or "submit" while a request is in flight.
export default function CodeEditor({ language, code, onLanguageChange, onCodeChange, onRun, onSubmit, onReset, busy, disabled }) {
  const locked = disabled || busy !== null;

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="flex items-center gap-2 px-3 py-2 border-b border-gray-200 bg-gray-50">
        <select
          className="border border-gray-300 rounded-md px-2 py-1 text-sm bg-white"
          value={language}
          onChange={(e) => onLanguageChange(e.target.value)}
          disabled={locked}
        >
          {LANGUAGES.map((l) => (
            <option key={l.id} value={l.id}>{l.label}</option>
          ))}
        </select>
        <button
          onClick={onReset}
          disabled={locked}
          className="text-xs text-gray-500 hover:text-gray-800 disabled:opacity-40"
          title="Replace your code with the starter template"
        >
          Reset
        </button>

        <div className="ml-auto flex gap-2">
          <button
            onClick={onRun}
            disabled={locked}
            className="px-3 py-1.5 rounded-md text-sm font-medium border border-gray-300 bg-white hover:bg-gray-100 disabled:opacity-40"
            title="Run against the sample tests"
          >
            {busy === "run" ? "Running…" : "Run"}
          </button>
          <button
            onClick={onSubmit}
            disabled={locked}
            className="px-3 py-1.5 rounded-md text-sm font-medium bg-green-600 hover:bg-green-700 text-white disabled:opacity-40"
            title="Run against all tests, including hidden ones"
          >
            {busy === "submit" ? "Submitting…" : "Submit"}
          </button>
        </div>
      </div>

      <div className="flex-1 min-h-0">
        <Editor
          language={language}
          value={code}
          onChange={(value) => onCodeChange(value ?? "")}
          options={{
            fontSize: 14,
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true, // re-measure when the panel resizes
            tabSize: 4,
            readOnly: disabled,
          }}
        />
      </div>
    </div>
  );
}
