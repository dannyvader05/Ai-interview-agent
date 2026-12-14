import { useState } from "react";
import InterviewRoom from "./InterviewRoom";
import InterviewSetup from "./InterviewSetup";

function App() {
  const [interview, setInterview] = useState(null);

  if (interview) {
    return <InterviewRoom interview={interview} onEnd={() => setInterview(null)} />;
  }
  return <InterviewSetup onStart={setInterview} />;
}

export default App;
