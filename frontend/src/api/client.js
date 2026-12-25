const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TIMEOUT_MS = 90_000;

export const MAX_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_TYPES = ["image/png", "image/jpeg"];

/** An error whose message can be shown to the user. Status 0 means there was no reply. */
export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.status = status;
  }
}

/** Check the file before sending it. Returns a message, or null if the file is fine. */
export function findFileProblem(file) {
  if (!ACCEPTED_TYPES.includes(file.type)) return "Choose a PNG or JPEG image.";
  if (file.size === 0) return "This file is empty. Choose another image.";
  if (file.size > MAX_BYTES) return "This file is larger than 10 MB. Choose a smaller image.";
  return null;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      credentials: "include", // send the login cookie
      signal: AbortSignal.timeout(TIMEOUT_MS),
      ...options,
    });
  } catch (error) {
    if (error.name === "TimeoutError") {
      throw new ApiError("The server took too long. Try again in a minute.");
    }
    throw new ApiError("Can't reach the server. Check that it is running, then try again.");
  }
  if (response.ok) return response;

  const body = await response.json().catch(() => null);
  const isReadable = response.status < 500 && typeof body?.detail === "string";
  throw new ApiError(
    isReadable ? body.detail : "Something went wrong on the server. Try again.",
    response.status,
  );
}

const get = async (path) => (await request(path)).json();

const post = (path, data = {}) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

function sendScan(path, file) {
  const form = new FormData();
  form.append("file", file);
  return request(path, { method: "POST", body: form });
}

export const getMe = () => get("/account/me");
export const signUp = async (form) => (await post("/account/signup", form)).json();
export const logIn = async (form) => (await post("/account/login", form)).json();
export const logOut = () => post("/account/logout");

export const analyzeScan = async (file) => (await sendScan("/predict", file)).json();
export const getReport = async (file) => (await sendScan("/report", file)).blob();

/** One page of a log. The path is /history, /clinic/log or /admin/log. */
export const getLog = (path, page) => get(`${path}?page=${page}`);
export const getClinic = () => get("/clinic");

export const getUsers = () => get("/admin/users");
export const getClinics = () => get("/admin/clinics");
/** Approve or reject. The kind is "users" or "clinics". */
export const review = (kind, id, status) => post(`/admin/${kind}/${id}/review`, { status });
