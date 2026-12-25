import { useRef, useState } from "react";
import { analyzeScan, findFileProblem, isPicture } from "../api/client.js";

const MAX_SCANS = 8; // keeps the browser's memory use small

const forget = ({ url }) => url && URL.revokeObjectURL(url);

/**
 * The scans of this visit. They live only in this browser tab, and are gone after log out or reload.
 * Kept above the pages, so a visit to History does not lose them.
 */
export function useScans(onLoggedOut) {
  // Newest first: { id, file, incoming, url, status, result, problem, saved }
  const [scans, setScans] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [fileProblem, setFileProblem] = useState(null);
  const nextId = useRef(1);

  const update = (id, changes) =>
    setScans((old) => old.map((scan) => (scan.id === id ? { ...scan, ...changes } : scan)));

  async function analyze({ id, file }) {
    update(id, { status: "working", problem: null });
    try {
      update(id, { status: "done", result: await analyzeScan(file) });
    } catch (error) {
      update(id, { status: "failed", problem: error.message });
      if (error.status === 401) onLoggedOut();
    }
  }

  /** `incoming` is the inbox entry, if an MRI machine sent this scan. */
  function add(file, incoming = null) {
    const problem = findFileProblem(file);
    setFileProblem(problem);
    if (problem) return;
    const url = isPicture(file) ? URL.createObjectURL(file) : null;
    const scan = { id: nextId.current++, file, incoming, url, status: "working" };
    scans.slice(MAX_SCANS - 1).forEach(forget);
    setScans((old) => [scan, ...old].slice(0, MAX_SCANS));
    setSelectedId(scan.id);
    analyze(scan);
  }

  function clear() {
    scans.forEach(forget);
    setScans([]);
    setSelectedId(null);
    setFileProblem(null);
  }

  function select(id) {
    setSelectedId(id);
    setFileProblem(null);
  }

  /** Remember that the report of this scan is in a patient's record. */
  const markSaved = (id, saved) => update(id, { saved });

  const selected = scans.find((scan) => scan.id === selectedId) ?? null;
  return { scans, selected, fileProblem, add, analyze, select, markSaved, clear };
}
