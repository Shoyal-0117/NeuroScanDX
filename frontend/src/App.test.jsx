import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import App from "./App.jsx";

const PNG = "iVBORw0KGgo=";
const TUMOR = {
  label: "glioma",
  confidence: 0.93,
  probabilities: { glioma: 0.93, meningioma: 0.05, notumor: 0.01, pituitary: 0.01 },
  tumor_share: 0.042,
  warnings: [],
  image_png: PNG,
  heatmap_png: PNG,
  mask_png: PNG,
};
const NO_TUMOR = { ...TUMOR, label: "notumor", tumor_share: null, mask_png: null };

const scanFile = () => new File(["scan"], "scan.png", { type: "image/png" });
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });

async function chooseAndAnalyze(fetchMock) {
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<App />);
  await user.upload(screen.getByLabelText(/choose a scan/i), scanFile());
  await user.click(screen.getByRole("button", { name: "Analyze scan" }));
  return user;
}

test("shows the demo notice and waits for a scan", () => {
  render(<App />);
  expect(screen.getByText(/not a diagnostic tool/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Analyze scan" })).toBeDisabled();
});

test("shows the prediction and lets the user switch layers", async () => {
  const fetchMock = vi.fn().mockResolvedValue(reply(TUMOR));
  const user = await chooseAndAnalyze(fetchMock);

  expect(await screen.findByRole("heading", { name: "Glioma" })).toBeInTheDocument();
  expect(screen.getByText(/93% confidence/)).toBeInTheDocument();
  expect(screen.getByText(/covers 4.2% of the image/)).toBeInTheDocument();
  expect(fetchMock.mock.calls[0][1].body.get("file").name).toBe("scan.png");

  expect(screen.getByAltText(/tumor outline/i)).toBeInTheDocument();
  expect(screen.queryByAltText(/heatmap/i)).not.toBeInTheDocument();
  await user.click(screen.getByLabelText(/heatmap/i));
  await user.click(screen.getByLabelText(/tumor outline/i));
  expect(screen.getByAltText(/heatmap/i)).toBeInTheDocument();
  expect(screen.queryByAltText(/tumor outline/i)).not.toBeInTheDocument();
});

test("explains a result without a tumor and shows its heatmap", async () => {
  await chooseAndAnalyze(vi.fn().mockResolvedValue(reply(NO_TUMOR)));

  expect(await screen.findByRole("heading", { name: "No tumor" })).toBeInTheDocument();
  expect(screen.getByText(/no outline is drawn/i)).toBeInTheDocument();
  expect(screen.getByAltText(/heatmap/i)).toBeInTheDocument();
  expect(screen.queryByLabelText(/tumor outline/i)).not.toBeInTheDocument();
});

test("shows warnings from the server", async () => {
  const warnings = ["The model is not confident about this result."];
  await chooseAndAnalyze(vi.fn().mockResolvedValue(reply({ ...TUMOR, warnings })));
  expect(await screen.findByText(warnings[0])).toBeInTheDocument();
});

test.each([
  ["a server message", reply({ detail: "This does not look like a brain MRI slice." }, 400), /does not look like/],
  ["a crash", new Response("Internal Server Error", { status: 500 }), /couldn't analyze/],
])("explains %s", async (_, response, message) => {
  await chooseAndAnalyze(vi.fn().mockResolvedValue(response));
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
});

test("can try again after a lost connection", async () => {
  const fetchMock = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Failed to fetch"))
    .mockResolvedValueOnce(reply(TUMOR));
  const user = await chooseAndAnalyze(fetchMock);

  expect(await screen.findByRole("alert")).toHaveTextContent(/can't reach/i);
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "Glioma" })).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("a new scan cancels the running analysis", async () => {
  let signal;
  const user = await chooseAndAnalyze(
    vi.fn((_, options) => {
      signal = options.signal;
      return new Promise((_, reject) => {
        signal.addEventListener("abort", () => reject(signal.reason));
      });
    }),
  );
  await user.click(screen.getByRole("button", { name: "Use another scan" }));

  expect(signal.aborted).toBe(true);
  expect(screen.getByText(/drop a brain mri slice/i)).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test.each([
  ["another type", new File(["x"], "notes.pdf", { type: "application/pdf" }), /PNG or JPEG image/],
  ["an empty file", new File([], "scan.png", { type: "image/png" }), /empty/],
  ["a huge file", new File([new Uint8Array(10 * 1024 * 1024 + 1)], "scan.png", { type: "image/png" }), /larger than 10 MB/],
])("refuses %s before sending it", (_, file, message) => {
  render(<App />);
  fireEvent.drop(screen.getByText(/drop a brain mri slice/i), { dataTransfer: { files: [file] } });
  expect(screen.getByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("button", { name: "Analyze scan" })).toBeDisabled();
});
