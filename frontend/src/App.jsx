import { useState } from "react";
import InterviewSetup from "./InterviewSetup";
import InterviewChat from "./InterviewChat";

function App() {
  const [interview, setInterview] = useState(null);

  if (interview) {
    return <InterviewChat interview={interview} onEnd={() => setInterview(null)} />;
  }
  return <InterviewSetup onStart={setInterview} />;
}

export default App;
