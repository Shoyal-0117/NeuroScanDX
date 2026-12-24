const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TIMEOUT_MS = 90_000;

export const MAX_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_TYPES = ["image/png", "image/jpeg"];

/** Check the file before sending it. Returns a message, or null if the file is fine. */
export function findFileProblem(file) {
  if (!ACCEPTED_TYPES.includes(file.type)) return "Choose a PNG or JPEG image.";
  if (file.size === 0) return "This file is empty. Choose another image.";
  if (file.size > MAX_BYTES) return "This file is larger than 10 MB. Choose a smaller image.";
  return null;
}

/** Send one scan to the API. Throws an Error whose message can be shown to the user. */
export async function analyzeScan(file, signal) {
  const form = new FormData();
  form.append("file", file);

  let response;
  try {
    response = await fetch(`${API_URL}/predict`, {
      method: "POST",
      body: form,
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
    });
  } catch (error) {
    if (error.name === "AbortError") throw error; // the user chose another scan
    if (error.name === "TimeoutError") {
      throw new Error("The analysis took too long. Try again in a minute.");
    }
    throw new Error("Can't reach the analysis server. Check that it is running, then try again.");
  }

  if (response.ok) return response.json();
  if (response.status === 400 || response.status === 429) {
    const body = await response.json().catch(() => null);
    if (body?.detail) throw new Error(body.detail);
  }
  throw new Error("The server couldn't analyze this scan. Try again, or use another image.");
}
