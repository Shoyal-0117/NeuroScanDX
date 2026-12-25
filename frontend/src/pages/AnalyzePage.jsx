import { useEffect, useState } from "react";
import { getReport } from "../api/client.js";
import Problem from "../components/Problem.jsx";
import ResultPanel from "../components/ResultPanel.jsx";
import ScanPicker from "../components/ScanPicker.jsx";
import ScanViewer from "../components/ScanViewer.jsx";
import { useSubmit } from "../hooks/useSubmit.js";

const SLOW_AFTER_MS = 8000;

/** The reading desk: scans of this visit, the viewer, and the result. State is in useScans. */
export default function AnalyzePage({ scans, selected, fileProblem, add, analyze, select }) {
  return (
    <div className="grid flex-1 lg:grid-cols-[104px_minmax(0,1fr)_384px]">
      <div className="on-black flex gap-3 overflow-x-auto bg-black p-4 max-lg:order-2 max-lg:empty:hidden lg:flex-col">
        {scans.map((scan) => (
          <button
            key={scan.id}
            type="button"
            aria-label={`Show scan ${scan.id}`}
            aria-current={scan === selected}
            className="size-18 shrink-0 cursor-pointer border border-line bg-black opacity-65 aria-[current=true]:border-2 aria-[current=true]:border-action aria-[current=true]:opacity-100"
            onClick={() => select(scan.id)}
          >
            <img src={scan.url} alt="" className="size-full object-contain" />
          </button>
        ))}
      </div>

      <div className="on-black relative overflow-hidden bg-black max-lg:aspect-square lg:min-h-165">
        {selected ? <ScanViewer key={selected.id} scan={selected} /> : <ScanPicker onPick={add} />}
      </div>

      <div
        aria-live="polite"
        className="flex flex-col gap-6 bg-panel px-5 py-7 max-lg:order-3 lg:px-6.5"
      >
        <Problem>{fileProblem}</Problem>
        {selected ? <Details key={selected.id} scan={selected} onRetry={analyze} /> : <Intro />}
        {selected && (
          <div className="mt-auto grid gap-2.5">
            {selected.status === "done" && <DownloadButton file={selected.file} />}
            <button type="button" className="btn btn-quiet" onClick={() => select(null)}>
              Analyze another scan
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function Details({ scan, onRetry }) {
  if (scan.status === "done") return <ResultPanel result={scan.result} />;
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

function DownloadButton({ file }) {
  const { submit, isBusy, problem } = useSubmit(async () => {
    const url = URL.createObjectURL(await getReport(file));
    const link = document.createElement("a");
    link.href = url;
    link.download = "neuroscandx-summary.pdf";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000); // after the browser has read it
  });
  return (
    <>
      <Problem>{problem}</Problem>
      <button type="button" className="btn" disabled={isBusy} onClick={submit}>
        {isBusy ? "Making the PDF" : "Download PDF"}
      </button>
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
        Remove names and other patient details from the image first. The scan is analyzed in memory
        and not stored.
      </p>
    </>
  );
}
