const NAMES = {
  glioma: "Glioma",
  meningioma: "Meningioma",
  pituitary: "Pituitary tumor",
  notumor: "No tumor",
};

const percent = (value, digits = 0) => `${(value * 100).toFixed(digits)}%`;

/** The prediction in words, how sure the model is, and how to read the layers. */
export default function ResultPanel({ result }) {
  const ranked = Object.entries(result.probabilities).sort((a, b) => b[1] - a[1]);
  return (
    <section aria-labelledby="result-title">
      <h2 id="result-title" className="text-5xl leading-tight font-bold text-balance">
        {NAMES[result.label]}
      </h2>
      <p className="mt-2 text-xl">
        The model's best match, with {percent(result.confidence)} confidence.
      </p>

      {result.warnings.map((warning) => (
        <p key={warning} className="mt-5 border-l-8 border-[#b86e00] bg-caution px-4 py-3">
          {warning}
        </p>
      ))}

      <h3 className="mt-8 text-lg font-bold">How the four options compare</h3>
      <ul className="mt-3 space-y-3">
        {ranked.map(([label, value], index) => (
          <li key={label}>
            <div className="flex justify-between">
              <span className={index === 0 ? "font-bold" : ""}>{NAMES[label]}</span>
              <span className="tabular-nums">{percent(value, 1)}</span>
            </div>
            <div className="mt-1 h-2.5 bg-film" aria-hidden="true">
              <div
                className={`h-full ${index === 0 ? "bg-action" : "bg-faded/60"}`}
                style={{ width: percent(value, 1) }}
              />
            </div>
          </li>
        ))}
      </ul>

      <h3 className="mt-8 text-lg font-bold">Reading the scan</h3>
      <div className="mt-2 max-w-prose space-y-3">
        {result.tumor_share > 0 && (
          <p>The outlined area covers {percent(result.tumor_share, 1)} of the image.</p>
        )}
        {result.label === "notumor" ? (
          <p>
            No outline is drawn, because no tumor was predicted. The heatmap is often spread out in
            this case, and that is expected.
          </p>
        ) : (
          <p>
            The heatmap shows which areas influenced the prediction. It is not a second outline, so
            the two may not match.
          </p>
        )}
        <p className="text-faded">
          Confidence is the model's own estimate. A confident answer can still be wrong.
        </p>
      </div>
    </section>
  );
}
