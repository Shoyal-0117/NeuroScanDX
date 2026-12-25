export const CLASS_NAMES = {
  glioma: "Glioma",
  meningioma: "Meningioma",
  pituitary: "Pituitary tumor",
  notumor: "No tumor",
};

export const ROLE_NAMES = {
  doctor: "Doctor",
  radiologist: "Radiologist",
  student: "Medical student",
  admin: "Admin",
};

export const STATUS_NAMES = { pending: "Waiting", approved: "Approved", rejected: "Blocked" };

export const percent = (value, digits = 0) => `${(value * 100).toFixed(digits)}%`;

/** One decimal, and never "100%", because the model is never certain. Same rule as in the PDF. */
export const formatProbability = (value) => (value > 0.999 ? "over 99.9%" : percent(value, 1));

export const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** The server sends UTC. This shows the reader's own time zone. */
export const formatTime = (time) =>
  new Date(time).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

export const formatDate = (time) =>
  new Date(time).toLocaleDateString("en-IN", { dateStyle: "medium" });
