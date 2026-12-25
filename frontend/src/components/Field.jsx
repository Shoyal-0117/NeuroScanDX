/** A labelled text box, with several lines if asked. Other props go to the input. */
export function Field({ label, hint, multiline, ...props }) {
  const Input = multiline ? "textarea" : "input";
  return (
    <label className="block font-semibold">
      {label}
      {hint && <span className="text-base font-normal text-soft"> {hint}</span>}
      <Input
        className="mt-1.5 block min-h-12 w-full border border-bar bg-raised px-3 py-2.5 font-normal"
        required
        {...props}
      />
    </label>
  );
}

/** A few options in one row, of which one is chosen. They are radio buttons underneath. */
export function Choice({ legend, hint, name, options, value, onChange }) {
  return (
    <fieldset>
      <legend className="font-semibold">
        {legend}
        {hint && <span className="text-base font-normal text-soft"> {hint}</span>}
      </legend>
      <div className="mt-1.5 grid grid-cols-3 divide-x divide-bar border border-bar">
        {options.map(([key, title]) => (
          <label
            key={key}
            className="flex min-h-12 cursor-pointer items-center justify-center bg-raised px-1.5 py-2 text-center has-checked:bg-action has-checked:font-bold has-checked:text-on-action has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-action"
          >
            <input
              type="radio"
              className="sr-only"
              name={name}
              checked={value === key}
              onChange={() => onChange(key)}
            />
            {title}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
