import { useRef, useState } from "react";
import { analyzeScan, findFileProblem } from "../api/client.js";

const MAX_SCANS = 8; // keeps the browser's memory use small

/**
 * The scans of this visit. They live only in this browser tab, and are gone after log out or reload.
 * Kept above the pages, so a visit to History does not lose them.
 */
export function useScans(onLoggedOut) {
  const [scans, setScans] = useState([]); // newest first: { id, file, url, status, result, problem }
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

  function add(file) {
    const problem = findFileProblem(file);
    setFileProblem(problem);
    if (problem) return;
    const scan = { id: nextId.current++, file, url: URL.createObjectURL(file), status: "working" };
    for (const old of scans.slice(MAX_SCANS - 1)) URL.revokeObjectURL(old.url);
    setScans((old) => [scan, ...old].slice(0, MAX_SCANS));
    setSelectedId(scan.id);
    analyze(scan);
  }

  function clear() {
    for (const scan of scans) URL.revokeObjectURL(scan.url);
    setScans([]);
    setSelectedId(null);
    setFileProblem(null);
  }

  function select(id) {
    setSelectedId(id);
    setFileProblem(null);
  }

  const selected = scans.find((scan) => scan.id === selectedId) ?? null;
  return { scans, selected, fileProblem, add, analyze, select, clear };
}
