/** An error message that screen readers announce. */
export default function Problem({ children }) {
  if (!children) return null;
  return (
    <p role="alert" className="border-l-6 border-bad bg-raised px-4 py-3">
      {children}
    </p>
  );
}
