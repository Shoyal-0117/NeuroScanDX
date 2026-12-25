import { useEffect, useState } from "react";
import { getReport } from "../api/client.js";
import DownloadButton from "../components/DownloadButton.jsx";
import Inbox, { describeSlices } from "../components/Inbox.jsx";
import PatientForm from "../components/PatientForm.jsx";
import Problem from "../components/Problem.jsx";
import ResultPanel from "../components/ResultPanel.jsx";
import SavedReport from "../components/SavedReport.jsx";
import ScanPicker from "../components/ScanPicker.jsx";
import ScanViewer from "../components/ScanViewer.jsx";

const SLOW_AFTER_MS = 8000;

/** The reading desk: scans of this visit, the viewer, and the result. State is in useScans. */
export default function AnalyzePage({ canSave, hasInbox, ...state }) {
  const { scans, selected, fileProblem, add, analyze, select, markSaved } = state;
  const layout = scans.length
    ? "lg:grid-cols-[104px_minmax(0,1fr)_384px]"
    : "lg:grid-cols-[minmax(0,1fr)_384px]";
  return (
    <div className={`grid flex-1 ${layout}`}>
      <div className="on-black flex gap-3 overflow-x-auto bg-black p-4 empty:hidden max-lg:order-2 lg:flex-col">
        {scans.map((scan) => (
          <button
            key={scan.id}
            type="button"
            aria-label={`Show scan ${scan.id}`}
            aria-current={scan === selected}
            className="size-18 shrink-0 cursor-pointer border border-line bg-black opacity-65 aria-[current=true]:border-2 aria-[current=true]:border-action aria-[current=true]:opacity-100"
            onClick={() => select(scan.id)}
          >
            <Thumbnail scan={scan} />
          </button>
        ))}
      </div>

      <div className={`flex flex-col lg:min-h-165 ${selected ? "on-black bg-black" : ""}`}>
        {selected ? (
          // Stays in view while the longer panel beside it scrolls.
          <div className="flex flex-1 flex-col lg:sticky lg:top-0 lg:max-h-[min(100dvh,48rem)]">
            <ScanViewer key={selected.id} scan={selected} />
          </div>
        ) : (
          <ScanPicker onPick={add} />
        )}
      </div>

      <div
        aria-live="polite"
        className="flex flex-col gap-6 bg-panel px-5 py-7 max-lg:order-3 lg:px-6.5"
      >
        <Problem>{fileProblem}</Problem>
        {selected ? <Details key={selected.id} scan={selected} onRetry={analyze} /> : <Intro />}
        {!selected && hasInbox && <Inbox onOpen={add} />}
        {selected?.status === "done" && canSave && (
          <Save key={`save ${selected.id}`} scan={selected} onSaved={markSaved} />
        )}
        {selected && (
          <div className="mt-auto grid gap-2.5">
            {selected.status === "done" && !selected.saved && (
              <DownloadButton
                load={() => getReport(selected.file)}
                name="neuroscandx-summary.pdf"
                title="Download PDF without a patient"
                className={canSave ? "btn btn-quiet" : "btn"}
              />
            )}
            <button type="button" className="btn btn-quiet" onClick={() => select(null)}>
              Analyze another scan
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/** A DICOM file has no picture until the server has read it. */
function Thumbnail({ scan }) {
  const src = scan.url ?? (scan.result && `data:image/png;base64,${scan.result.image_png}`);
  if (!src) return "MRI";
  return <img src={src} alt="" className="size-full object-contain" />;
}

/** The form opens by itself when the MRI file came with patient details. */
function Save({ scan, onSaved }) {
  const { details } = scan.result;
  const [isOpen, setIsOpen] = useState(Boolean(details?.number || details?.name));
  if (scan.saved) return <SavedReport saved={scan.saved} />;
  if (!isOpen) {
    return (
      <button type="button" className="btn" onClick={() => setIsOpen(true)}>
        Save to a patient
      </button>
    );
  }
  return (
    <PatientForm
      file={scan.file}
      incomingId={scan.incoming?.id}
      details={details}
      onSaved={(saved) => onSaved(scan.id, saved)}
    />
  );
}

function Details({ scan, onRetry }) {
  if (scan.status === "done") {
    return (
      <>
        <ResultPanel result={scan.result} />
        {scan.incoming && (
          <section>
            <h2>From {scan.incoming.machine_name}</h2>
            <p className="mt-1.5 text-soft">
              {describeSlices(scan.incoming)}. You see the slice with the surest tumor, or without a
              tumor the one that shows the most brain. Look at the other slices too.
            </p>
          </section>
        )}
      </>
    );
  }
  if (scan.status === "working") return <Working />;
  return (
    <>
      <h1>No result</h1>
      <Problem>{scan.problem}</Problem>
      <button type="button" className="btn" onClick={() => onRetry(scan)}>
        Try again
      </button>
    </>
  );
}

function Working() {
  const [isSlow, setIsSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);
  return (
    <>
      <h1>Analyzing the scan</h1>
      <p className="text-soft">
        {isSlow
          ? "Still working. The first analysis after a break can take longer."
          : "This usually takes a few seconds."}
      </p>
    </>
  );
}

function Intro() {
  return (
    <>
      <h1>Analyze one slice</h1>
      <p>
        The model chooses between glioma, meningioma, pituitary tumor and no tumor. If it predicts a
        tumor, it outlines the area.
      </p>
      <p className="text-soft">
        A file from an MRI machine can fill in the patient's details for you. Nothing is stored unless
        you save the report to a patient.
      </p>
    </>
  );
}
