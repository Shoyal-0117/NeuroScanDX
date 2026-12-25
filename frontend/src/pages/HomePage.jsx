import { SiteLogo } from "../components/Logo.jsx";

const HEADLINE = ["Find the tumor.", "Name it.", "Show why."];
const STEPS = [
  [
    "Add the scan",
    "Upload the file from the MRI machine, or a PNG or JPEG picture. Patient details in a machine file are filled in for you.",
  ],
  [
    "See the evidence",
    "Get the likely tumor type, its outline and box, and a heatmap of what shaped the answer.",
  ],
  [
    "Keep the record",
    "Save a PDF report. The next scan of the same patient shows what the earlier ones found.",
  ],
];

const FACTS = [
  ["Measured, not promised", "On 1,000 test images that it had never seen, the model got 94.9% right. The About page also shows where it fails."],
  ["Checked people only", "An admin reviews every doctor, radiologist, student and clinic before they can analyze a scan."],
  ["Your clinic's records stay yours", "Only your clinic's own staff can open its patients and reports on this site. Other clinics and students can't."],
];

const COLUMNS =
  "mx-auto grid w-full max-w-[1180px] gap-x-11 gap-y-7 px-4 md:grid-cols-3 lg:px-6";

export default function HomePage() {
  return (
    <>
      <div className="grid flex-1 lg:min-h-140 lg:grid-cols-2">
        <div className="self-center px-4 py-10 lg:py-14 lg:pr-14 lg:pl-[max(24px,calc(50vw-566px))]">
          <h1 className="text-[44px] leading-[1.02] tracking-tight lg:text-[68px]">
            {HEADLINE.map((line) => (
              <span key={line} className="block">
                {line}{" "}
              </span>
            ))}
          </h1>
          <p className="mt-5 max-w-xl text-xl text-soft">
            NeuroScanDX reads a brain MRI slice in seconds. It names the likely tumor type, marks
            where it is, and shows you what the answer is based on.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href="#/signup" className="btn">
              Create an account
            </a>
            <a href="#/login" className="btn btn-quiet">
              Log in
            </a>
          </div>
        </div>
        <div className="grid items-end justify-items-center bg-panel px-6 pt-10 lg:pt-14">
          <SiteLogo className="w-full max-w-65 lg:max-w-115" />
        </div>
      </div>

      <section className="bg-action py-10 text-on-action lg:py-12">
        <h2 className="mx-auto max-w-[1180px] px-4 text-[28px] lg:px-6">From scan to report</h2>
        <ol className={`${COLUMNS} mt-6`}>
          {STEPS.map(([title, text], index) => (
            <li key={title}>
              <h3 className="text-xl font-bold">
                {index + 1}. {title}
              </h3>
              <p className="mt-1.5">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="bg-panel py-10 lg:py-12">
        <h2 className="mx-auto max-w-[1180px] px-4 text-[28px] lg:px-6">Built to be questioned</h2>
        <div className={`${COLUMNS} mt-6`}>
          {FACTS.map(([title, text]) => (
            <div key={title}>
              <h3 className="text-xl font-bold">{title}</h3>
              <p className="mt-1.5 text-soft">{text}</p>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
