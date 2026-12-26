/**
 * A table on wide screens, and one block per row on a phone.
 * Each row is { id, cells }. A column with an empty title holds buttons.
 */
export default function Table({ label, columns, rows, empty }) {
  if (rows.length === 0) return <p className="bg-panel px-4 py-5 text-soft">{empty}</p>;
  return (
    <div className="overflow-x-auto bg-panel">
      <table aria-label={label} className="w-full border-collapse text-left max-md:block">
        <thead className="max-md:sr-only">
          <tr className="border-b border-line">
            {columns.map((column) => (
              <th key={column} scope="col" className="px-3 py-3 font-semibold text-soft lg:px-4">
                {column || <span className="sr-only">Change</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="max-md:block">
          {rows.map(({ id, cells }) => (
            <tr key={id} className="border-b border-line last:border-0 max-md:block max-md:py-3">
              {cells.map((cell, index) => (
                <td
                  key={columns[index]}
                  data-label={columns[index]}
                  className="px-3 py-3 break-words lg:px-4 max-md:grid max-md:grid-cols-[8.2rem_1fr] max-md:py-1 max-md:before:text-soft max-md:before:content-[attr(data-label)] max-md:empty:hidden max-md:data-[label='']:block"
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
