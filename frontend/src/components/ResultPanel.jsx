import { CLASS_NAMES, formatProbability, percent } from "../format.js";

/** The prediction in words, how sure the model is, and how to read the layers. */
export default function ResultPanel({ result }) {
  const ranked = Object.entries(result.probabilities).sort((a, b) => b[1] - a[1]);
  return (
    <>
      <section>
        <h1 className="text-[38px]">{CLASS_NAMES[result.label]}</h1>
        <p className="mt-1 text-lg text-soft">
          Best match, {formatProbability(result.confidence)} confidence
        </p>
      </section>

      {result.warnings.map((warning) => (
        <p key={warning} className="bg-caution px-4 py-3 text-on-caution">
          {warning}
        </p>
      ))}

      <section>
        <h2>All four options</h2>
        <ul className="mt-2 space-y-2">
          {ranked.map(([label, value], index) => (
            <li key={label} className="grid grid-cols-[8rem_1fr_5.6rem] items-center gap-3">
              {CLASS_NAMES[label]}
              <span className="h-3.5 bg-line" aria-hidden="true">
                <span
                  className={`block h-full ${index === 0 ? "bg-action" : "bg-bar"}`}
                  style={{ width: percent(value, 1) }}
                />
              </span>
              <span className="text-right font-bold whitespace-nowrap tabular-nums">{formatProbability(value)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>Reading the scan</h2>
        <p className="mt-1.5 text-soft">
          {result.tumor_share > 0 &&
            `The outlined area covers ${percent(result.tumor_share, 1)} of the image. The green box surrounds it. Both are the model's estimate and can be in the wrong place, even when the tumor type is right. `}
          {result.label === "notumor"
            ? "No outline is drawn, because no tumor was predicted. The heatmap is often spread out in this case."
            : "The heatmap shows what influenced the answer. It does not mark the tumor."}{" "}
          A confident answer can still be wrong.
        </p>
      </section>
    </>
  );
}
