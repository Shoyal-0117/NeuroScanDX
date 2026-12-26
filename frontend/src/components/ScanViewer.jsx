import { useState } from "react";
import { CLASS_NAMES } from "../format.js";
import TumorBoxImage from "./TumorBoxImage.jsx";

const LAYER = "absolute inset-0 size-full object-contain";
const png = (data) => `data:image/png;base64,${data}`;

/** The scan with its result layers, next to a second picture that only marks the tumor. */
export default function ScanViewer({ scan }) {
  const [show, setShow] = useState({ outline: true, heatmap: true, box: true });
  const { result } = scan;
  const src = result ? png(result.image_png) : scan.url; // a DICOM file has no url
  const hasOutline = result?.tumor_share > 0;
  const buttons = hasOutline
    ? [
        ["outline", "Tumor outline"],
        ["heatmap", "Heatmap"],
        ["box", "Tumor box"],
      ]
    : [["heatmap", "Heatmap"]];
  return (
    <>
      <div className="grid flex-1 gap-1 lg:auto-cols-fr lg:grid-flow-col">
        <div className="relative overflow-hidden max-lg:aspect-square">
          {src ? (
            <img className={LAYER} src={src} alt="The scan you chose" />
          ) : (
            <p className="absolute inset-0 grid place-content-center text-soft">{scan.file.name}</p>
          )}
          {result && show.heatmap && (
            <img
              className={LAYER}
              src={png(result.heatmap_png)}
              alt="Heatmap of the areas that influenced the prediction"
            />
          )}
          {hasOutline && show.outline && (
            <img className={LAYER} src={png(result.mask_png)} alt="Predicted tumor outline" />
          )}
          {scan.status === "working" && (
            <div className="scan-line absolute inset-x-0 h-[3px] bg-white shadow-[0_0_24px_6px_#ffffff80]" />
          )}
        </div>
        {hasOutline && show.box && (
          <div className="relative overflow-hidden max-lg:aspect-square">
            <TumorBoxImage
              src={png(result.image_png)}
              width={result.image_width}
              height={result.image_height}
              boxes={result.tumor_boxes}
              name={CLASS_NAMES[result.label]}
            />
          </div>
        )}
      </div>
      {result && (
        <div className="flex flex-wrap justify-center gap-2 px-2 py-3.5">
          {buttons.map(([layer, title]) => (
            <button
              key={layer}
              type="button"
              aria-pressed={show[layer]}
              className="min-h-11 cursor-pointer border border-bar bg-panel px-3 font-semibold aria-pressed:border-action aria-pressed:bg-action aria-pressed:text-on-action sm:px-4"
              onClick={() => setShow({ ...show, [layer]: !show[layer] })}
            >
              {title}
            </button>
          ))}
        </div>
      )}
    </>
  );
}
