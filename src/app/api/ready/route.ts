export async function GET() {
  try {
    const res = await fetch(process.env.FASTAPI_URL + "/ready", {
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    });
    if (res.ok) return Response.json({ status: "ready" });
  } catch {}
  return Response.json({ status: "unavailable" }, { status: 503 });
}
