export const title = "Install a template update";
export function state(v) {
  if (v.active === 2) return "New version selected";
  return { idle: "Previous version usable", downloading: "Downloading update", received: "Download complete", verified: "Archive verified", cached: "Verified copy cached", stopped: "Update stopped, previous version usable" }[v.stage];
}
export function step(action, from, to) {
  if (action === "Check") return to.stage === "verified" ? "archive passes verification" : "archive fails verification";
  return { Start: "request update", Receive: "download finishes", Cache: "store verified content", Activate: "select cached version", Interrupt: "interrupt update", RetryCached: "retry with verified cache", Done: "use selected version" }[action];
}
