const LAYER = "absolute inset-0 size-full object-contain";

/** The scan, with the result layers stacked on top of it. */
export default function ScanViewer({ previewUrl, result, layers, isWorking }) {
  const png = (data) => `data:image/png;base64,${data}`;
  return (
    <div className="relative aspect-square w-full overflow-hidden bg-black">
      <img
        className={LAYER}
        src={result ? png(result.image_png) : previewUrl}
        alt="The scan you chose"
      />
      {result && layers.heatmap && (
        <img
          className={LAYER}
          src={png(result.heatmap_png)}
          alt="Heatmap of the areas that influenced the prediction"
        />
      )}
      {result?.mask_png && layers.outline && (
        <img className={LAYER} src={png(result.mask_png)} alt="Predicted tumor outline" />
      )}
      {isWorking && (
        <div className="scan-line absolute inset-x-0 h-[3px] bg-white shadow-[0_0_24px_6px_#ffffff80]" />
      )}
    </div>
  );
}
