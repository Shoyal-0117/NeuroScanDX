const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TIMEOUT_MS = 90_000;

export const MAX_BYTES = 10 * 1024 * 1024;
const PICTURE_TYPES = ["image/png", "image/jpeg"];
const DICOM_NAME = /\.(dcm|dicom|ima)$/i;
export const ACCEPTED_FILES = [...PICTURE_TYPES, "application/dicom", ".dcm", ".dicom", ".ima"];

/** The browser can show PNG and JPEG by itself, but not DICOM. */
export const isPicture = (file) => PICTURE_TYPES.includes(file.type);

/** MRI machines often write names without an ending, so a file of unknown type is also let through. */
const mayBeDicom = (file) =>
  file.type === "" || file.type === "application/dicom" || DICOM_NAME.test(file.name);

/** An error whose message can be shown to the user. Status 0 means there was no reply. */
export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.status = status;
  }
}

/** Check the file before sending it. Returns a message, or null if the file is fine. */
export function findFileProblem(file) {
  if (!isPicture(file) && !mayBeDicom(file)) return "Choose a DICOM, PNG or JPEG file.";
  if (file.size === 0) return "This file is empty. Choose another one.";
  if (file.size > MAX_BYTES) return "This file is larger than 10 MB. Choose a smaller one.";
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

function sendScan(path, file, fields = {}) {
  const form = new FormData();
  form.append("file", file);
  for (const [name, value] of Object.entries(fields)) form.append(name, value);
  return request(path, { method: "POST", body: form });
}

export const getMe = () => get("/account/me");
export const signUp = async (form) => (await post("/account/signup", form)).json();
export const logIn = async (form) => (await post("/account/login", form)).json();
export const logOut = () => post("/account/logout");

export const analyzeScan = async (file) => (await sendScan("/predict", file)).json();
export const getReport = async (file) => (await sendScan("/report", file)).blob();

/**
 * Save the report of a scan in a patient's record. The server analyzes the scan again.
 * A scan from an MRI machine has an incomingId, and leaves the inbox.
 */
export async function saveReport(file, details, incomingId) {
  const fields = { details: JSON.stringify(details) };
  if (incomingId) fields.incoming_id = incomingId;
  return (await sendScan("/patients/reports", file, fields)).json();
}
export const getPatients = (search, page) =>
  get(`/patients?${new URLSearchParams({ search, page })}`);
export const getPatient = (id) => get(`/patients/${id}`);
export const deletePatient = (id) => post(`/patients/${id}/delete`);
export const getSavedReport = async (id) => (await request(`/reports/${id}`)).blob();

export const getIncoming = () => get("/incoming");
export const openIncoming = async (id) => (await request(`/incoming/${id}/file`)).blob();
export const removeIncoming = (id) => post(`/incoming/${id}/delete`);

export const getMachines = () => get("/clinic/machines");
export const addMachine = (name) => post("/clinic/machines", { name });
export const sendTestScan = (id) => post(`/clinic/machines/${id}/test`);
export const removeMachine = (id) => post(`/clinic/machines/${id}/delete`);

/** One page of a log. The path is /history, /clinic/log or /admin/log. */
export const getLog = (path, page) => get(`${path}?page=${page}`);
export const getClinic = () => get("/clinic");

export const getUsers = () => get("/admin/users");
export const getClinics = () => get("/admin/clinics");
/** Approve or reject. The kind is "users" or "clinics". */
export const review = (kind, id, status) => post(`/admin/${kind}/${id}/review`, { status });
