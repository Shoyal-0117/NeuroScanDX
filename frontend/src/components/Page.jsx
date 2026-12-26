/** The normal page frame: a title, an optional line below it, and the content. */
export default function Page({ title, intro, children }) {
  return (
    <div className="mx-auto w-full max-w-[1180px] px-4 py-7 lg:px-6 lg:py-10">
      <h1>{title}</h1>
      {intro && <p className="mt-1 text-soft">{intro}</p>}
      <div className="mt-6">{children}</div>
    </div>
  );
}
