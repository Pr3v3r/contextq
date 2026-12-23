import { auth } from "@/auth";
import { prisma } from "@/lib/prisma";
import { sameSite } from "@/lib/gateway";
import { NextRequest } from "next/server";

export async function POST(req:NextRequest){
  const userId=(await auth())?.user?.id;
  if(!userId || !sameSite(req))return new Response(null,{status:403});
  const body=await req.json().catch(()=>null);
  if(typeof body?.id!=="string" || typeof body?.helpful!=="boolean")return new Response(null,{status:400});
  const updated=await prisma.message.updateMany({where:{userId,id:body.id,role:"assistant",document:{userId}},data:{helpful:body.helpful}});
  return new Response(null,{status:updated.count?204:404});
}
