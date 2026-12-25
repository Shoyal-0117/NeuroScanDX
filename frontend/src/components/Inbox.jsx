import { useEffect } from "react";
import { getIncoming, openIncoming, removeIncoming } from "../api/client.js";
import { CLASS_NAMES, formatProbability, formatTime } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import { useSubmit } from "../hooks/useSubmit.js";
import Problem from "./Problem.jsx";

const REFRESH_MS = 15_000;

/** Scans that an MRI machine sent to this clinic and nobody has checked yet. */
export default function Inbox({ onOpen }) {
  const { data: scans, problem, reload } = useLoad(getIncoming);
  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS);
    return () => clearInterval(timer);
  }, [reload]);

  if (!scans?.length) return null; // most clinics never connect a machine
  return (
    <section>
      <h2>Waiting from the MRI machine ({scans.length})</h2>
      <p className="mt-1 text-soft">A scan leaves this list once you save or remove it.</p>
      <Problem>{problem}</Problem>
      <ul className="mt-3 grid gap-3">
        {scans.map((scan) => (
          <IncomingScan key={scan.id} scan={scan} onOpen={onOpen} onChange={reload} />
        ))}
      </ul>
    </section>
  );
}

function IncomingScan({ scan, onOpen, onChange }) {
  const name = scan.patient_name || "No name given";
  const open = useSubmit(async () => {
    const file = new File([await openIncoming(scan.id)], `${name}.dcm`, { type: "application/dicom" });
    onOpen(file, scan);
  });
  const remove = useSubmit(async () => {
    if (!window.confirm(`Remove the scan of ${name} without saving it?`)) return;
    await removeIncoming(scan.id);
    await onChange();
  });
  const place = [scan.patient_number, scan.body_part].filter(Boolean).join(", ");
  return (
    <li className="grid gap-1 bg-raised px-4 py-3.5">
      <p className="font-bold">{name}</p>
      {place && <p className="text-soft">{place}</p>}
      <p>
        {scan.label
          ? `${CLASS_NAMES[scan.label]}, ${formatProbability(scan.confidence)}`
          : `Not analyzed. ${scan.problem}`}
      </p>
      {scan.label && <p className="text-soft">{describeSlices(scan)}</p>}
      <p className="text-soft">
        {scan.machine_name}, {formatTime(scan.received_at)}
      </p>
      <Problem>{open.problem ?? remove.problem}</Problem>
      <div className="mt-1.5 flex gap-2.5">
        {scan.label && (
          <button
            type="button"
            className="btn btn-small"
            aria-label={`Open ${name}`}
            disabled={open.isBusy}
            onClick={open.submit}
          >
            Open
          </button>
        )}
        <button
          type="button"
          className="btn btn-quiet btn-small"
          aria-label={`Remove ${name}`}
          disabled={remove.isBusy}
          onClick={remove.submit}
        >
          Remove
        </button>
      </div>
    </li>
  );
}

export const describeSlices = ({ slices, analyzed, tumor_slices: tumor }) =>
  `${slices} ${slices === 1 ? "slice" : "slices"} received, ${analyzed} analyzed, tumor predicted on ${tumor}`;
