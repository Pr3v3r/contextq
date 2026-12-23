ALTER TABLE "Document"
  ADD COLUMN digest TEXT,
  ADD COLUMN state TEXT NOT NULL DEFAULT 'legacy',
  ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN deadline TIMESTAMPTZ,
  ADD COLUMN error TEXT,
  ADD COLUMN payload BYTEA,
  ADD COLUMN chunks JSONB,
  ADD COLUMN vectors BYTEA,
  ADD COLUMN version TEXT,
  ADD COLUMN "finishedAt" TIMESTAMPTZ;
CREATE UNIQUE INDEX "Document_userId_digest_key" ON "Document" ("userId", digest);
CREATE INDEX "Document_state_deadline_idx" ON "Document" (state, deadline);
ALTER TABLE "Message"
  ADD COLUMN sources JSONB,
  ADD COLUMN helpful BOOLEAN,
  ADD COLUMN answered BOOLEAN,
  ADD COLUMN usage JSONB;
CREATE INDEX "Message_documentId_createdAt_idx" ON "Message" ("documentId","createdAt");
