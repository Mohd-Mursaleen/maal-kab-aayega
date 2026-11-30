import { useState } from "react";
import Workshop from "./Workshop.jsx";
import Intro, { shouldPlayIntro } from "./Intro.jsx";

export default function App() {
  const [intro, setIntro] = useState(shouldPlayIntro);
  return (
    <>
      <Workshop />
      {intro && <Intro onDone={() => setIntro(false)} />}
    </>
  );
}
