import { useState } from "react";

const LAYER = "absolute inset-0 size-full object-contain";
const png = (data) => `data:image/png;base64,${data}`;

/** The scan with the result layers on top, and a button to show or hide each layer. */
export default function ScanViewer({ scan }) {
  const [layers, setLayers] = useState({ outline: true, heatmap: true });
  const { result } = scan;
  const hasOutline = result?.tumor_share > 0;
  const toggle = (name) => setLayers({ ...layers, [name]: !layers[name] });
  return (
    <>
      <img
        className={LAYER}
        src={result ? png(result.image_png) : scan.url}
        alt="The scan you chose"
      />
      {result && layers.heatmap && (
        <img
          className={LAYER}
          src={png(result.heatmap_png)}
          alt="Heatmap of the areas that influenced the prediction"
        />
      )}
      {hasOutline && layers.outline && (
        <img className={LAYER} src={png(result.mask_png)} alt="Predicted tumor outline" />
      )}
      {scan.status === "working" && (
        <div className="scan-line absolute inset-x-0 h-[3px] bg-white shadow-[0_0_24px_6px_#ffffff80]" />
      )}
      {result && (
        <div className="absolute inset-x-0 bottom-3 flex justify-center gap-2.5 lg:bottom-5">
          {hasOutline && (
            <LayerButton isOn={layers.outline} onClick={() => toggle("outline")}>
              Tumor outline
            </LayerButton>
          )}
          <LayerButton isOn={layers.heatmap} onClick={() => toggle("heatmap")}>
            Heatmap
          </LayerButton>
        </div>
      )}
    </>
  );
}

function LayerButton({ isOn, onClick, children }) {
  return (
    <button
      type="button"
      aria-pressed={isOn}
      className="min-h-11 cursor-pointer border border-bar bg-panel px-4 font-semibold aria-pressed:border-action aria-pressed:bg-action aria-pressed:text-on-action"
      onClick={onClick}
    >
      {children}
    </button>
  );
}
