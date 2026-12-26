import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import App from "./App.jsx";

const PNG = "iVBORw0KGgo=";
const TUMOR = {
  label: "glioma",
  confidence: 0.93,
  probabilities: { glioma: 0.93, meningioma: 0.05, notumor: 0.01, pituitary: 0.01 },
  tumor_share: 0.042,
  tumor_boxes: [{ x: 20, y: 30, width: 40, height: 50 }],
  image_width: 200,
  image_height: 100,
  warnings: [],
  details: null,
  image_png: PNG,
  heatmap_png: PNG,
  mask_png: PNG,
};
const NO_TUMOR = { ...TUMOR, label: "notumor", tumor_share: null, tumor_boxes: [], mask_png: null };
const CLINIC = {
  id: 1,
  name: "Demo Clinic",
  registration_number: "CL-77",
  registered_by: "Meera",
  status: "approved",
  created_at: "2026-12-24T10:00:00Z",
};
const READER = {
  id: 2,
  name: "Reader",
  email: "reader@example.com",
  role: "radiologist",
  id_number: "MR-1",
  institution: "Demo Hospital",
  status: "approved",
  manages_clinic: false,
  can_analyze: true,
  clinic: null,
};
const STUDENT = { ...READER, id: 3, name: "Asha", role: "student", status: "pending", can_analyze: false };
const ADMIN = { ...READER, id: 1, name: "Boss", role: "admin" };

const DETAILS = {
  number: "MRN-1",
  name: "Mina Sample",
  sex: "female",
  age: 46,
  weight_kg: 61.5,
  conditions: "Pacemaker",
  referred_by: "Dr Ravi Example",
  scan_date: "2025-03-10",
  body_part: "Brain",
};
const REPORT = {
  id: 4,
  created_at: "2023-01-05T08:00:00Z",
  exam_date: "2023-01-05",
  age: 44,
  weight_kg: null,
  conditions: "",
  referred_by: "Dr Ravi Example",
  body_part: "Brain",
  analyzed_by: "Reader (radiologist)",
  label: "notumor",
  confidence: 0.97,
  tumor_share: null,
};
const PATIENT = { id: 12, number: "MRN-1", name: "Mina Sample", sex: "female" };
const PATIENT_LINE = { ...PATIENT, reports: 1, last_exam: "2023-01-05", last_label: "notumor" };

const reply = (body, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status });
const scanFile = (name = "scan.png") => new File(["scan"], name, { type: "image/png" });

/** Open the app with a pretend server: { "POST /predict": () => reply(...) }. */
async function openApp(account, routes = {}, page = "analyze") {
  const server = vi.fn(async (url, options = {}) => {
    const { pathname } = new URL(url);
    const key = `${options.method ?? "GET"} ${pathname}`;
    if (routes[key]) return routes[key](options);
    if (key === "GET /account/me") {
      return account ? reply(account) : reply({ detail: "Log in to continue." }, 401);
    }
    throw new Error(`The test did not expect ${key}`);
  });
  vi.stubGlobal("fetch", server);
  window.location.hash = `/${page}`;
  const user = userEvent.setup();
  render(<App />);
  await waitFor(() => expect(screen.getByRole("main")).not.toBeEmptyDOMElement());
  const calls = (key) =>
    server.mock.calls.filter(
      ([url, options = {}]) => `${options.method ?? "GET"} ${new URL(url).pathname}` === key,
    );
  return { user, calls };
}

async function analyze(response, routes = {}) {
  const app = await openApp(READER, { "POST /predict": () => response, ...routes });
  await app.user.upload(screen.getByLabelText(/choose a scan/i), scanFile());
  return app;
}

beforeEach(() => localStorage.clear());

test("a visitor sees the home page, the demo notice and no private menu", async () => {
  await openApp(null, {}, "home");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/find the tumor/i);
  expect(screen.getByRole("link", { name: "NeuroScanDX" })).toBeInTheDocument();
  expect(screen.getAllByAltText(/NeuroScanDX logo/)[0]).toBeInTheDocument();
  expect(screen.getByText(/not a diagnostic tool/i)).toBeInTheDocument();
  const footer = screen.getByRole("contentinfo");
  expect(footer).toHaveTextContent("© 2026 NeuroScanDX");
  expect(footer).toHaveTextContent("Created by Shoyal Haldar and Ayaz Anwar");
  expect(screen.queryByRole("link", { name: "History" })).not.toBeInTheDocument();
});

test.each(["analyze", "history", "admin", "clinic"])("%s asks a visitor to log in", async (page) => {
  await openApp(null, {}, page);
  expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
});

test("logging in opens the workspace, logging out forgets the scans", async () => {
  const { user, calls } = await openApp(
    null,
    {
      "POST /account/login": () => reply(READER),
      "POST /account/logout": () => reply(null, 204),
      "POST /predict": () => reply(TUMOR),
    },
    "login",
  );
  const logIn = async () => {
    await user.type(screen.getByLabelText("Email"), "reader@example.com");
    await user.type(screen.getByLabelText("Password"), "correct horse");
    await user.click(screen.getByRole("button", { name: "Log in" }));
  };
  await logIn();
  await user.upload(await screen.findByLabelText(/choose a scan/i), scanFile());
  expect(await screen.findByRole("button", { name: /show scan/i })).toBeInTheDocument();
  const [, options] = calls("POST /account/login")[0];
  expect(options.credentials).toBe("include");

  await user.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByRole("link", { name: "Create an account" })).toBeInTheDocument();
  await user.click(screen.getAllByRole("link", { name: "Log in" })[0]);
  await logIn();
  expect(await screen.findByLabelText(/choose a scan/i)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /show scan/i })).not.toBeInTheDocument();
});

test("a wrong password is explained", async () => {
  const { user } = await openApp(
    null,
    { "POST /account/login": () => reply({ detail: "The email or password is wrong." }, 401) },
    "login",
  );
  await user.type(screen.getByLabelText("Email"), "reader@example.com");
  await user.type(screen.getByLabelText("Password"), "wrong");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/password is wrong/);
});

test("a student signs up, registers a clinic, and waits for approval", async () => {
  const { user, calls } = await openApp(
    null,
    { "POST /account/signup": () => reply(STUDENT, 201) },
    "signup",
  );
  await user.click(screen.getByLabelText("Medical student"));
  await user.type(screen.getByLabelText("Full name"), "Asha");
  await user.type(screen.getByLabelText("Email"), "asha@example.com");
  await user.type(screen.getByLabelText("College ID number"), "MC-1");
  await user.type(screen.getByLabelText("College name"), "Demo College");
  await user.type(screen.getByLabelText(/^Password/), "correct horse");
  await user.click(screen.getByLabelText("Register a clinic"));
  await user.type(screen.getByLabelText("Clinic name"), "Demo Clinic");
  await user.type(screen.getByLabelText("Clinic registration number"), "CL-77");
  await user.click(screen.getByRole("button", { name: "Create account" }));

  expect(await screen.findByRole("heading", { name: /waiting for approval/i })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Analyze" })).not.toBeInTheDocument();
  expect(JSON.parse(calls("POST /account/signup")[0][1].body)).toEqual({
    role: "student",
    name: "Asha",
    email: "asha@example.com",
    id_number: "MC-1",
    institution: "Demo College",
    password: "correct horse",
    clinic_code: null,
    new_clinic: { name: "Demo Clinic", registration_number: "CL-77" },
  });
});

test("a waiting person gets in after approval", async () => {
  let current = STUDENT;
  const { user } = await openApp(null, { "GET /account/me": () => reply(current) });
  expect(await screen.findByRole("heading", { name: /account is waiting/i })).toBeInTheDocument();
  current = { ...STUDENT, status: "approved", can_analyze: true };
  await user.click(screen.getByRole("button", { name: "Check again" }));
  expect(await screen.findByLabelText(/choose a scan/i)).toBeInTheDocument();
});

test.each([
  [{ status: "rejected" }, /account was not approved/i],
  [{ status: "approved", clinic: { ...CLINIC, status: "pending" } }, /clinic is waiting/i],
  [{ status: "approved", clinic: { ...CLINIC, status: "rejected" } }, /clinic was not approved/i],
])("explains why someone cannot analyze yet: %o", async (changes, title) => {
  await openApp({ ...STUDENT, ...changes });
  expect(screen.getByRole("heading", { name: title })).toBeInTheDocument();
});

test("shows the prediction and lets the user switch layers", async () => {
  const { user, calls } = await analyze(reply(TUMOR));

  expect(await screen.findByRole("heading", { name: "Glioma" })).toBeInTheDocument();
  expect(screen.getByText(/93.0% confidence/)).toBeInTheDocument();
  expect(screen.getByText(/covers 4.2% of the image/)).toBeInTheDocument();
  expect(calls("POST /predict")[0][1].body.get("file").name).toBe("scan.png");

  await user.click(screen.getByRole("button", { name: "Heatmap" }));
  expect(screen.getByAltText(/tumor outline/i)).toBeInTheDocument();
  expect(screen.queryByAltText(/heatmap/i)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Heatmap" }));
  await user.click(screen.getByRole("button", { name: "Tumor outline" }));
  expect(screen.getByAltText(/heatmap/i)).toBeInTheDocument();
  expect(screen.queryByAltText(/tumor outline/i)).not.toBeInTheDocument();
});

test("marks the tumor with a labelled box in a second image", async () => {
  const { user } = await analyze(reply(TUMOR));
  const image = await screen.findByRole("img", { name: /box around the predicted glioma/i });
  expect(within(image).getByText("Glioma")).toBeInTheDocument();
  expect(screen.getByText(/can be in the wrong place/)).toBeInTheDocument();
  expect(image.querySelector("rect")).toHaveAttribute("width", "40");
  await user.click(screen.getByRole("button", { name: "Tumor box" }));
  expect(image).not.toBeInTheDocument();
});

test("draws no box when the outline step finds nothing", async () => {
  await analyze(reply({ ...TUMOR, tumor_share: 0, tumor_boxes: [] }));
  expect(await screen.findByRole("heading", { name: "Glioma" })).toBeInTheDocument();
  expect(screen.queryByRole("img", { name: /box around/i })).not.toBeInTheDocument();
});

test("explains a result without a tumor", async () => {
  await analyze(reply(NO_TUMOR));
  expect(await screen.findByRole("heading", { name: "No tumor" })).toBeInTheDocument();
  expect(screen.getByText(/no outline is drawn/i)).toBeInTheDocument();
  expect(screen.getByAltText(/heatmap/i)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Tumor outline" })).not.toBeInTheDocument();
  expect(screen.queryByRole("img", { name: /box around/i })).not.toBeInTheDocument();
});

test("never claims to be completely sure", async () => {
  const probabilities = { glioma: 0.99996, meningioma: 0.00004, notumor: 0, pituitary: 0 };
  await analyze(reply({ ...TUMOR, confidence: 0.99996, probabilities }));
  expect(await screen.findByText(/over 99.9% confidence/)).toBeInTheDocument();
  expect(screen.queryByText(/100/)).not.toBeInTheDocument();
});

test("shows warnings from the server", async () => {
  const warnings = ["The model is not confident about this result."];
  await analyze(reply({ ...TUMOR, warnings }));
  expect(await screen.findByText(warnings[0])).toBeInTheDocument();
});

test("keeps the scans of this visit and each one's own result", async () => {
  const replies = [reply(TUMOR), reply(NO_TUMOR)];
  const { user } = await openApp(READER, {
    "POST /predict": () => replies.shift(),
    "GET /history": () => reply({ lines: [], total: 0 }),
  });
  await user.upload(screen.getByLabelText(/choose a scan/i), scanFile("one.png"));
  await screen.findByRole("heading", { name: "Glioma" });
  await user.click(screen.getByRole("button", { name: "Analyze another scan" }));
  await user.upload(screen.getByLabelText(/choose a scan/i), scanFile("two.png"));
  await screen.findByRole("heading", { name: "No tumor" });

  await user.click(screen.getByRole("link", { name: "History" }));
  expect(await screen.findByText("Nothing has been logged yet.")).toBeInTheDocument();
  await user.click(screen.getByRole("link", { name: "Analyze" }));
  await user.click(await screen.findByRole("button", { name: "Show scan 1" }));
  expect(screen.getByRole("heading", { name: "Glioma" })).toBeInTheDocument();
});

test.each([
  ["a server message", () => reply({ detail: "This does not look like a brain MRI slice." }, 400), /does not look like/],
  ["a crash", () => new Response("Internal Server Error", { status: 500 }), /something went wrong/i],
])("explains %s", async (_, makeResponse, message) => {
  await analyze(makeResponse());
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
});

test("can try again after a lost connection", async () => {
  let isOnline = false;
  const { user } = await openApp(READER, {
    "POST /predict": () => {
      if (!isOnline) throw new TypeError("Failed to fetch");
      return reply(TUMOR);
    },
  });
  await user.upload(screen.getByLabelText(/choose a scan/i), scanFile());
  expect(await screen.findByRole("alert")).toHaveTextContent(/can't reach/i);
  isOnline = true;
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "Glioma" })).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("asks to log in again when the login has ended", async () => {
  await analyze(reply({ detail: "Log in to continue." }, 401));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});

test("downloads the PDF for the chosen scan", async () => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  const { user, calls } = await analyze(reply(TUMOR), {
    "POST /report": () => new Response("%PDF", { status: 200 }),
  });
  await user.click(await screen.findByRole("button", { name: /download pdf/i }));
  await waitFor(() => expect(click).toHaveBeenCalledOnce());
  expect(click.mock.contexts[0].download).toBe("neuroscandx-summary.pdf");
  expect(calls("POST /report")[0][1].body.get("file").name).toBe("scan.png");
  click.mockRestore();
});

test.each([
  ["another type", new File(["x"], "notes.pdf", { type: "application/pdf" }), /DICOM, PNG or JPEG/],
  ["an empty file", new File([], "scan.png", { type: "image/png" }), /empty/],
  ["a huge file", new File([new Uint8Array(10 * 1024 * 1024 + 1)], "scan.png", { type: "image/png" }), /larger than 10 MB/],
])("refuses %s before sending it", async (_, file, message) => {
  const { calls } = await openApp(READER);
  fireEvent.drop(screen.getByText(/drop a brain mri slice/i), { dataTransfer: { files: [file] } });
  expect(screen.getByRole("alert")).toHaveTextContent(message);
  expect(calls("POST /predict")).toHaveLength(0);
});

test("fills the patient form from an MRI file and saves the report", async () => {
  const { user, calls } = await openApp(READER, {
    "POST /predict": () => reply({ ...TUMOR, details: DETAILS }),
    "GET /patients": () => reply({ patients: [PATIENT_LINE], total: 1 }),
    "POST /patients/reports": () => reply({ report_id: 9, patient_id: 12, earlier: [REPORT] }, 201),
  });
  const file = new File(["DICM"], "IM0001", { type: "" });
  fireEvent.drop(screen.getByText(/drop a brain mri slice/i), { dataTransfer: { files: [file] } });

  expect(await screen.findByText(/filled in from the MRI file/i)).toBeInTheDocument();
  expect(screen.getByLabelText("Full name")).toHaveValue("Mina Sample");
  expect(screen.getByLabelText("Female")).toBeChecked();
  await user.click(screen.getByLabelText("Patient number"));
  await user.tab();
  expect(await screen.findByText(/already has 1 report/)).toBeInTheDocument();
  await user.clear(screen.getByLabelText("Weight, kg"));
  await user.click(screen.getByRole("button", { name: "Save report" }));

  expect(await screen.findByText("Report 9 is saved")).toBeInTheDocument();
  expect(screen.getByText(/5 Jan 2023/)).toHaveTextContent("No tumor, 97.0%");
  expect(screen.getByText(/not confirmed diagnoses/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Open patient record" })).toHaveAttribute("href", "#/patients/12");
  const form = calls("POST /patients/reports")[0][1].body;
  expect(form.get("file").name).toBe("IM0001");
  const { body_part, ...sent } = { ...DETAILS, weight_kg: null };
  expect(body_part).toBe("Brain"); // the server reads it from the file itself
  expect(JSON.parse(form.get("details"))).toEqual(sent);
});

test("a picture has no details, so the form opens on request and explains refusals", async () => {
  const { user } = await analyze(reply(TUMOR), {
    "GET /patients": () => reply({ patients: [], total: 0 }),
    "POST /patients/reports": () => reply({ detail: "This scan is already saved." }, 409),
  });
  await user.click(await screen.findByRole("button", { name: "Save to a patient" }));
  await user.type(screen.getByLabelText("Patient number"), "7");
  await user.type(screen.getByLabelText("Full name"), "Mina");
  await user.click(screen.getByRole("button", { name: "Save report" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/already saved/);
});

test("opens a scan that an MRI machine sent and saves it out of the inbox", async () => {
  const incoming = {
    id: 5,
    machine_name: "Scanner 1",
    received_at: "2026-12-25T08:00:00Z",
    patient_number: "MRN-1",
    patient_name: "Mina Sample",
    body_part: "Brain",
    scan_date: "2026-12-25",
    slices: 20,
    analyzed: 18,
    tumor_slices: 3,
    label: "glioma",
    confidence: 0.93,
    problem: "",
  };
  const knee = { ...incoming, id: 6, patient_name: "Ravi", body_part: "Knee", label: null, problem: "Only brains." };
  const { user, calls } = await openApp(
    { ...READER, clinic: CLINIC },
    {
      "GET /incoming": () => reply([incoming, knee]),
      "GET /incoming/5/file": () => new Response("DICM"),
      "POST /predict": () => reply({ ...TUMOR, details: DETAILS }),
      "POST /patients/reports": () => reply({ report_id: 9, patient_id: 12, earlier: [] }, 201),
    },
  );
  expect(await screen.findByText(/20 slices received, 18 analyzed, tumor predicted on 3/)).toBeInTheDocument();
  expect(screen.getByText("Not analyzed. Only brains.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Open Ravi" })).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Open Mina Sample" }));
  expect(await screen.findByRole("heading", { name: "From Scanner 1" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Save report" }));
  expect(await screen.findByText("Report 9 is saved")).toBeInTheDocument();
  expect(calls("POST /patients/reports")[0][1].body.get("incoming_id")).toBe("5");
});

test("students see no patient records", async () => {
  const student = { ...STUDENT, status: "approved", can_analyze: true };
  const { user } = await openApp(
    student,
    { "POST /predict": () => reply({ ...TUMOR, details: DETAILS }) },
    "patients/12",
  );
  await user.upload(screen.getByLabelText(/choose a scan/i), scanFile());
  await screen.findByRole("heading", { name: "Glioma" });
  expect(screen.queryByText(/save to a patient/i)).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Patients" })).not.toBeInTheDocument();
});

test("finds a patient, opens an old report and deletes the record", async () => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  vi.stubGlobal("confirm", vi.fn(() => true));
  const { user, calls } = await openApp(
    READER,
    {
      "GET /patients": () => reply({ patients: [PATIENT_LINE], total: 1 }),
      "GET /patients/12": () => reply({ ...PATIENT, can_delete: true, reports: [REPORT] }),
      "GET /reports/4": () => new Response("%PDF", { status: 200 }),
      "POST /patients/12/delete": () => reply(null, 204),
    },
    "patients",
  );
  await user.type(await screen.findByLabelText("Name or patient number"), "mina");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await waitFor(() => expect(calls("GET /patients").at(-1)[0]).toMatch(/search=mina/));

  window.location.hash = screen.getByRole("link", { name: "Mina Sample" }).getAttribute("href");
  expect(await screen.findByText("Patient number MRN-1, Female")).toBeInTheDocument();
  expect(screen.getByText("44 years")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Download report 4" }));
  await waitFor(() => expect(click).toHaveBeenCalled());
  expect(click.mock.contexts[0].download).toBe("neuroscandx-report-4.pdf");

  await user.click(screen.getByRole("button", { name: "Delete this patient" }));
  expect(await screen.findByRole("heading", { name: "Patients" })).toBeInTheDocument();
  expect(calls("POST /patients/12/delete")).toHaveLength(1);
  click.mockRestore();
});

test("history shows the log and turns its pages", async () => {
  const line = (id) => ({
    id,
    time: "2026-12-25T08:50:00Z",
    action: "analyzed a scan",
    detail: `Result ${id}`,
    user_name: "Reader",
    role: "radiologist",
    clinic_name: "",
  });
  const { user, calls } = await openApp(
    READER,
    { "GET /history": () => reply({ lines: [line(1)], total: 60 }) },
    "history",
  );
  expect(await screen.findByText("Analyzed a scan")).toBeInTheDocument();
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Older" }));
  expect(await screen.findByText("Page 2 of 2")).toBeInTheDocument();
  expect(calls("GET /history").at(-1)[0]).toMatch(/page=2$/);
});

test("a clinic manager sees the code, the staff and the clinic log", async () => {
  const manager = { ...READER, name: "Meera", manages_clinic: true, clinic: CLINIC };
  let machines = [];
  const { user } = await openApp(
    manager,
    {
      "GET /clinic": () => reply({ clinic: CLINIC, join_code: "K7QM4TXR", members: [manager, STUDENT] }),
      "GET /clinic/machines": () => reply({ port: 11112, can_test: true, machines }),
      "POST /clinic/machines": () => {
        machines = [{ id: 1, name: "Scanner 1", receiver_name: "NSDX_K7QM4TXR", last_contact: null }];
        return reply(machines[0], 201);
      },
      "POST /clinic/machines/1/test": () => reply(null, 204),
      "GET /clinic/log": () => reply({ lines: [], total: 0 }),
    },
    "clinic",
  );
  expect(await screen.findByText("K7QM4TXR")).toBeInTheDocument();
  const staff = within(screen.getByRole("table", { name: "Staff" }));
  expect(staff.getByText("Radiologist, manager")).toBeInTheDocument();
  expect(staff.getByText("Waiting")).toBeInTheDocument();
  await user.type(await screen.findByLabelText("Machine name"), "Scanner 1");
  await user.click(screen.getByRole("button", { name: "Add machine" }));
  expect(await screen.findByText("NSDX_K7QM4TXR")).toBeInTheDocument();
  expect(screen.getByText(/port 11112/)).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Send a test scan" }));
  expect(await screen.findByText(/test scan has arrived/)).toBeInTheDocument();
});

test("an admin approves a person and a clinic", async () => {
  const waiting = { ...CLINIC, status: "pending" };
  let users = [STUDENT, ADMIN];
  const { user, calls } = await openApp(
    ADMIN,
    {
      "GET /admin/users": () => reply(users),
      "GET /admin/clinics": () => reply([waiting]),
      "POST /admin/users/3/review": () => {
        users = [{ ...STUDENT, status: "approved" }, ADMIN];
        return reply(users[0]);
      },
    },
    "admin",
  );
  expect(await screen.findByRole("button", { name: "Approvals (2)" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Approve Demo Clinic" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Approve Asha" }));
  expect(await screen.findByText("Nobody is waiting.")).toBeInTheDocument();
  expect(JSON.parse(calls("POST /admin/users/3/review")[0][1].body)).toEqual({ status: "approved" });

  await user.click(screen.getByRole("button", { name: "Accounts" }));
  expect(screen.getByRole("button", { name: "Block Asha" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Block Boss" })).not.toBeInTheDocument();
});

test("other people cannot open the admin page", async () => {
  const { calls } = await openApp(READER, {}, "admin");
  expect(screen.getByLabelText(/choose a scan/i)).toBeInTheDocument();
  expect(calls("GET /admin/users")).toHaveLength(0);
});

test("light mode is remembered", async () => {
  const { user } = await openApp(null, {}, "home");
  expect(document.documentElement.dataset.theme).toBe("dark");
  await user.click(screen.getByRole("switch", { name: "Light mode" }));
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("neuroscandx-theme")).toBe("light");
});

test("the about page is open to everyone and names the makers and the weak point", async () => {
  await openApp(null, {}, "about");
  expect(screen.getByText(/16 of 860 tumors/)).toBeInTheDocument();
  expect(document.title).toBe("About | NeuroScanDX");
  expect(screen.getByRole("heading", { name: "Shoyal Haldar" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Ayaz Anwar" })).toBeInTheDocument();
  expect(screen.getByText(/ACM Student Chapter/)).toBeInTheDocument();
  expect(screen.getByText(/keen interest in emerging technologies/)).toBeInTheDocument();
});
