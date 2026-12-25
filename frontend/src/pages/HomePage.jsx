import { SiteLogo } from "../components/Logo.jsx";

const FACTS = [
  [
    "Accounts are checked by a person",
    "An admin reviews your registration number or college ID before you can analyze a scan.",
  ],
  [
    "Scans are never stored",
    "Each image is analyzed in memory. The usage log records who, when and the result, not the scan.",
  ],
  [
    "Clinics register once",
    "After approval, a clinic gets a code. Staff use it to join, and the manager sees the clinic's log.",
  ],
];

export default function HomePage() {
  return (
    <>
      <div className="grid flex-1 lg:min-h-140 lg:grid-cols-2">
        <div className="self-center px-4 py-10 lg:py-14 lg:pr-14 lg:pl-[max(24px,calc(50vw-566px))]">
          <h1 className="text-4xl leading-[1.08] tracking-tight lg:text-[50px]">
            A second look at one brain MRI slice
          </h1>
          <p className="mt-5 max-w-xl text-xl text-soft">
            NeuroScanDX suggests a tumor type, outlines the area, and shows what influenced its
            answer. Built for doctors, radiologists and medical students to study how such a model
            behaves.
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
      <div className="bg-panel">
        <div className="mx-auto grid max-w-[1180px] gap-6 px-4 py-9 md:grid-cols-3 md:gap-11 lg:px-6">
          {FACTS.map(([title, text]) => (
            <section key={title}>
              <h2>{title}</h2>
              <p className="mt-1.5 text-soft">{text}</p>
            </section>
          ))}
        </div>
      </div>
    </>
  );
}
