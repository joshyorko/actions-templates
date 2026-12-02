export const title = "Review one flagged invoice";
export function state(v) {
  if (v.doc.exports.length) return "Export receipt available";
  return { flagged: "Awaiting review", returned: "Returned for correction", confirmed: "Confirmed for export" }[v.doc.phase];
}
export function step(action, from, to) {
  if (action === "Submit") return to.doc.phase === "confirmed" ? "reviewer confirms current revision" : "reviewer requests a correction";
  if (action === "Resubmit") return "submit corrected invoice";
  return "generate export receipt";
}
