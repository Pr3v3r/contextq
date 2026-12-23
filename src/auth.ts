import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import Google from "next-auth/providers/google";
import { PrismaAdapter } from "@auth/prisma-adapter";
import { prisma } from "@/lib/prisma";

export const demo =
  process.env.AUTH_URL === "http://localhost:3000" &&
  (process.env.LOCAL_DEMO_SECRET?.length ?? 0) >= 32;

export const { handlers, signIn, signOut, auth } = NextAuth({
  adapter: PrismaAdapter(prisma),
  providers: [
    ...(demo
      ? [
          Credentials({
            credentials: { secret: {} },
            async authorize(credentials) {
              if (!demo || credentials.secret !== process.env.LOCAL_DEMO_SECRET)
                return null;
              return prisma.user.upsert({
                where: { id: "local-demo" },
                update: {},
                create: { id: "local-demo", name: "Student" },
              });
            },
          }),
        ]
      : []),
    Google({
      clientId: process.env.GOOGLE_CLIENT_ID!,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
    }),
  ],
  session: {
    strategy: "jwt",
  },
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        token.id = user.id;
      }
      return token;
    },
    async session({ session, token }) {
      if (token) {
        session.user.id = token.id as string;
      }
      return session;
    },
  },
});
