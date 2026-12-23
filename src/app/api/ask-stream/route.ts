import { NextRequest } from "next/server";
import { forward } from "@/lib/gateway";
export function POST(req: NextRequest) {
  return forward(req, "/ask-stream", 16384);
}
