ALTER TABLE "interview_turn"
    ADD COLUMN "client_turn_id" UUID,
    ADD COLUMN "ended_by" TEXT,
    ADD COLUMN "audio_sha256" TEXT,
    ADD COLUMN "next_action" TEXT,
    ADD COLUMN "next_question" TEXT;

CREATE UNIQUE INDEX "interview_turn_client_turn_id_key" ON "interview_turn" ("client_turn_id");
