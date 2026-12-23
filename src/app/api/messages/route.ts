import { auth } from "@/auth";
import { prisma } from "@/lib/prisma";
import { NextRequest } from "next/server";
export async function GET(req: NextRequest) {
  const userId = (await auth())?.user?.id;
  if (!userId) return new Response(null, { status: 401 });
  const documentId = req.nextUrl.searchParams.get("documentId");
  if (!documentId) return new Response(null, { status: 400 });
  const doc = await prisma.document.findUnique({
    where: { userId_documentId: { userId, documentId } },
    select: {
      messages: {
        where: { userId },
        select: {
          id: true,
          role: true,
          content: true,
          sources: true,
          helpful: true,
        },
        orderBy: { createdAt: "asc" },
      },
    },
  });
  return doc ? Response.json(doc) : new Response(null, { status: 404 });
}
