import { STATUS_NAMES } from "../format.js";

const COLORS = { approved: "font-semibold text-good", rejected: "font-semibold text-bad" };

export default function Status({ value }) {
  return <span className={COLORS[value] ?? ""}>{STATUS_NAMES[value]}</span>;
}
