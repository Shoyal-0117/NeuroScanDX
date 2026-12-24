import { useState } from "react";
import { ACCEPTED_TYPES } from "../api/client.js";

/** The empty viewer. Accepts a click, the keyboard, or a dropped file. */
export default function ScanPicker({ onPick }) {
  const [isOver, setIsOver] = useState(false);

  function handleDrop(event) {
    event.preventDefault();
    setIsOver(false);
    const file = event.dataTransfer.files[0];
    if (file) onPick(file);
  }

  return (
    <label
      className={`flex aspect-square w-full cursor-pointer flex-col items-center justify-center gap-5 bg-black p-8 text-center text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-3 has-focus-visible:outline-action ${isOver ? "ring-4 ring-outline ring-inset" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={handleDrop}
    >
      <HeadOutline />
      <span className="text-2xl font-semibold">Drop a brain MRI slice here</span>
      <span className="bg-white px-5 py-2.5 text-lg font-semibold text-ink">Choose a scan</span>
      <span className="text-white/75">PNG or JPEG, up to 10 MB</span>
      <input
        type="file"
        className="sr-only"
        accept={ACCEPTED_TYPES.join(",")}
        onChange={(event) => {
          const file = event.target.files[0];
          event.target.value = ""; // so the same file can be chosen again
          if (file) onPick(file);
        }}
      />
    </label>
  );
}

function HeadOutline() {
  return (
    <svg viewBox="0 0 120 140" className="w-28 md:w-36" fill="none" aria-hidden="true">
      <g stroke="#6f8496" strokeWidth="2" strokeLinecap="round">
        <ellipse cx="60" cy="70" rx="50" ry="62" />
        <ellipse cx="60" cy="70" rx="43" ry="55" />
        <path d="M60 15v30M60 98v27" />
        <path d="M55 50c-3 12-3 18-15 32 11-2 17-8 18-20M65 50c3 12 3 18 15 32-11-2-17-8-18-20" />
        <path d="M17 60c9 0 12-5 11-12M103 60c-9 0-12-5-11-12M20 92c9-1 13 3 13 10M100 92c-9-1-13 3-13 10" />
      </g>
    </svg>
  );
}
