import { useState } from "react";
import { ACCEPTED_TYPES } from "../api/client.js";
import HeadOutline from "./HeadOutline.jsx";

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
      className={`flex flex-1 cursor-pointer flex-col items-center justify-center gap-4 p-6 text-center max-lg:aspect-square has-focus-visible:outline-3 has-focus-visible:-outline-offset-6 has-focus-visible:outline-action ${isOver ? "ring-4 ring-action ring-inset" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={handleDrop}
    >
      <HeadOutline className="w-24 md:w-32" />
      <span className="text-2xl font-bold">Drop a brain MRI slice here</span>
      <span className="btn">Choose a scan</span>
      <span className="text-soft">PNG or JPEG, up to 10 MB</span>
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
