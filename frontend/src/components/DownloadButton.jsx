import { useSubmit } from "../hooks/useSubmit.js";
import Problem from "./Problem.jsx";

/** Fetch a PDF and hand it to the browser as a download. */
export default function DownloadButton({ load, name, title, className = "btn" }) {
  const { submit, isBusy, problem } = useSubmit(async () => {
    const url = URL.createObjectURL(await load());
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000); // after the browser has read it
  });
  return (
    <>
      <Problem>{problem}</Problem>
      <button type="button" className={className} disabled={isBusy} onClick={submit}>
        {isBusy ? "Preparing the PDF" : title}
      </button>
    </>
  );
}
