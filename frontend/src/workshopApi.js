export async function workshopRequest(path, body, options = {}) {
  const multipart = body instanceof FormData;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    const response = await fetch("/api/workshop/" + path, {
      method: body === undefined ? "GET" : "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: {
        "X-Munshi-Request": "1",
        ...(!multipart && body !== undefined
          ? { "Content-Type": "application/json" }
          : {}),
      },
      ...(body !== undefined
        ? { body: multipart ? body : JSON.stringify(body) }
        : {}),
      ...options,
      signal: controller.signal,
    });
    const result = await response.json();
    if (!response.ok)
      throw new Error(
        result.error ||
          result.detail ||
          "The workshop could not complete that action.",
      );
    return result;
  } catch (error) {
    if (error.name === "AbortError")
      throw new Error(
        "The connection timed out. Retry the same action safely.",
      );
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

export const newRequestId = () =>
  globalThis.crypto?.randomUUID?.() ||
  Date.now().toString(36) + Math.random().toString(36).slice(2);
export const workshopLabels = {
  owner: "Verma ji",
  gupta: "Gupta Steel",
  sharma: "Sharma Fasteners",
  vikram: "Vikram",
  store: "Factory gate",
};
export const money = (number) =>
  new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(number);
export function materialStatus(line, request) {
  if (line.status === "received")
    return `${money(line.received_qty)} ${line.unit} received`;
  if (request?.promised_date)
    return `Vikram: dispatch promised ${request.promised_date}${request.eta_note ? " · " + request.eta_note : ""}. Arrival unconfirmed.`;
  if (line.arrival_date && line.arrival_reported)
    return `Arrival reported: ${line.arrival_date}${line.status === "delayed" ? " · late" : ""}`;
  if (line.dispatch_date)
    return `Dispatch ${line.vendor_stage === "departed" ? "reported" : "planned"}: ${line.dispatch_date}. Arrival unconfirmed.`;
  return "Waiting for supplier update";
}
