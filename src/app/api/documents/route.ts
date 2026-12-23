import { auth } from "@/auth";
import { prisma } from "@/lib/prisma";
import { sameSite } from "@/lib/gateway";
import { NextRequest } from "next/server";

export async function GET() {
  const userId = (await auth())?.user?.id;
  if (!userId) return new Response(null, { status: 401 });
  const documents = await prisma.document.findMany({
    where: { userId },
    orderBy: { createdAt: "desc" },
    select: {
      id: true,
      documentId: true,
      filename: true,
      totalChunks: true,
      createdAt: true,
      state: true,
    },
  });
  return Response.json({ documents });
}

export async function DELETE(req: NextRequest) {
  const userId = (await auth())?.user?.id;
  const documentId = req.nextUrl.searchParams.get("id");
  if (!userId || !sameSite(req)) return new Response(null, { status: 403 });
  if (!documentId) return new Response(null, { status: 400 });
  const deleted = await prisma.document.deleteMany({
    where: { userId, documentId },
  });
  return new Response(null, { status: deleted.count ? 204 : 404 });
}
