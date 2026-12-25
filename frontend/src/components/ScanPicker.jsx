import { useState } from "react";
import { ACCEPTED_FILES } from "../api/client.js";
import HeadOutline from "./HeadOutline.jsx";

/** The place to add a scan. Accepts a click, the keyboard, or a dropped file. */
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
      className={`m-4 flex flex-1 cursor-pointer flex-col items-center justify-center gap-4 border-2 border-dashed p-6 text-center max-lg:min-h-90 lg:m-6 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-action ${isOver ? "border-action bg-raised" : "border-bar bg-panel"}`}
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
      <span className="text-soft">DICOM, PNG or JPEG, up to 10 MB</span>
      <input
        type="file"
        className="sr-only"
        accept={ACCEPTED_FILES.join(",")}
        onChange={(event) => {
          const file = event.target.files[0];
          event.target.value = ""; // so the same file can be chosen again
          if (file) onPick(file);
        }}
      />
    </label>
  );
}
