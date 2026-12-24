/** Switches for the two result layers, with a key that explains their colors. */
export default function LayerControls({ hasOutline, layers, onChange }) {
  const toggle = (name) => (event) => onChange({ ...layers, [name]: event.target.checked });
  return (
    <fieldset className="mt-4 flex flex-wrap gap-x-8 gap-y-3">
      <legend className="sr-only">Show on the scan</legend>
      {hasOutline && (
        <Switch checked={layers.outline} onChange={toggle("outline")} label="Tumor outline">
          <span className="size-4 border-[3px] border-outline bg-black" />
        </Switch>
      )}
      <Switch checked={layers.heatmap} onChange={toggle("heatmap")} label="Heatmap">
        <span className="h-4 w-14 bg-linear-to-r from-[#581c87] via-[#ea5a4a] to-[#fde047]" />
        <span className="text-faded">weak to strong</span>
      </Switch>
    </fieldset>
  );
}

function Switch({ checked, onChange, label, children }) {
  return (
    <label className="flex min-h-11 cursor-pointer items-center gap-2.5">
      <input type="checkbox" className="size-5 accent-action" checked={checked} onChange={onChange} />
      <span className="font-semibold">{label}</span>
      {children}
    </label>
  );
}
