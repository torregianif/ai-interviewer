CREATE TABLE "role" (
    "id" UUID NOT NULL,
    "name" TEXT NOT NULL,

    CONSTRAINT "role_pkey" PRIMARY KEY ("id")
);

CREATE TABLE "bank_question" (
    "id" UUID NOT NULL,
    "role_id" UUID NOT NULL,
    "position" INTEGER NOT NULL,
    "text" TEXT NOT NULL,
    "rubric" TEXT,

    CONSTRAINT "bank_question_pkey" PRIMARY KEY ("id")
);

CREATE TABLE "candidate" (
    "id" UUID NOT NULL,
    "first_name" TEXT NOT NULL,
    "last_name" TEXT NOT NULL,
    "email" TEXT NOT NULL,

    CONSTRAINT "candidate_pkey" PRIMARY KEY ("id")
);

CREATE TABLE "interview" (
    "id" UUID NOT NULL,
    "candidate_id" UUID NOT NULL,
    "role_id" UUID,
    "role_name" TEXT NOT NULL,
    "skills" TEXT,
    "source" TEXT NOT NULL,
    "status" TEXT NOT NULL,
    "started_at" TIMESTAMPTZ(6),
    "ended_at" TIMESTAMPTZ(6),
    "question_limit" INTEGER NOT NULL DEFAULT 10,
    "answer_time_seconds" INTEGER NOT NULL DEFAULT 60,
    "max_follow_ups" INTEGER NOT NULL DEFAULT 1,

    CONSTRAINT "interview_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "interview_source_check" CHECK ("source" IN ('bank', 'generated'))
);

CREATE TABLE "interview_question" (
    "id" UUID NOT NULL,
    "interview_id" UUID NOT NULL,
    "position" INTEGER NOT NULL,
    "text" TEXT NOT NULL,
    "source" TEXT NOT NULL,
    "rubric" TEXT,

    CONSTRAINT "interview_question_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "interview_question_source_check" CHECK ("source" IN ('bank', 'generated'))
);

CREATE TABLE "interview_turn" (
    "id" UUID NOT NULL,
    "interview_question_id" UUID NOT NULL,
    "sequence" INTEGER NOT NULL,
    "speaker" TEXT NOT NULL,
    "kind" TEXT NOT NULL,
    "transcript" TEXT,
    "audio_url" TEXT,
    "duration_seconds" INTEGER,

    CONSTRAINT "interview_turn_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "interview_turn_speaker_check" CHECK ("speaker" IN ('interviewer', 'candidate')),
    CONSTRAINT "interview_turn_kind_check" CHECK ("kind" IN ('question', 'answer', 'follow_up_question', 'follow_up_answer'))
);

CREATE TABLE "judgment_question" (
    "id" UUID NOT NULL,
    "interview_question_id" UUID NOT NULL,
    "score" INTEGER NOT NULL,
    "summary" TEXT NOT NULL,
    "model" TEXT NOT NULL,
    "prompt_version" TEXT NOT NULL,
    "created_at" TIMESTAMPTZ(6) NOT NULL,

    CONSTRAINT "judgment_question_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "judgment_question_score_check" CHECK ("score" IN (0, 1, 2))
);

CREATE TABLE "judgment_interview" (
    "id" UUID NOT NULL,
    "interview_id" UUID NOT NULL,
    "score" INTEGER NOT NULL,
    "summary" TEXT NOT NULL,
    "model" TEXT NOT NULL,
    "prompt_version" TEXT NOT NULL,
    "created_at" TIMESTAMPTZ(6) NOT NULL,

    CONSTRAINT "judgment_interview_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "judgment_interview_score_check" CHECK ("score" IN (0, 1, 2))
);

CREATE TABLE "app_settings" (
    "id" INTEGER NOT NULL,
    "question_limit" INTEGER NOT NULL DEFAULT 10,
    "answer_time_seconds" INTEGER NOT NULL DEFAULT 60,
    "max_follow_ups" INTEGER NOT NULL DEFAULT 1,

    CONSTRAINT "app_settings_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "app_settings_id_check" CHECK ("id" = 1)
);

CREATE TABLE "metric" (
    "id" UUID NOT NULL,
    "interview_id" UUID,
    "operation" TEXT NOT NULL,
    "latency_ms" INTEGER NOT NULL,
    "input_tokens" INTEGER,
    "output_tokens" INTEGER,
    "estimated_cost" DECIMAL(12,6),
    "matched" INTEGER,
    "total" INTEGER,
    "created_at" TIMESTAMPTZ(6) NOT NULL,

    CONSTRAINT "metric_pkey" PRIMARY KEY ("id")
);

ALTER TABLE "bank_question" ADD CONSTRAINT "bank_question_role_id_fkey" FOREIGN KEY ("role_id") REFERENCES "role"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "interview" ADD CONSTRAINT "interview_candidate_id_fkey" FOREIGN KEY ("candidate_id") REFERENCES "candidate"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "interview" ADD CONSTRAINT "interview_role_id_fkey" FOREIGN KEY ("role_id") REFERENCES "role"("id") ON DELETE SET NULL ON UPDATE CASCADE;

ALTER TABLE "interview_question" ADD CONSTRAINT "interview_question_interview_id_fkey" FOREIGN KEY ("interview_id") REFERENCES "interview"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "interview_turn" ADD CONSTRAINT "interview_turn_interview_question_id_fkey" FOREIGN KEY ("interview_question_id") REFERENCES "interview_question"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "judgment_question" ADD CONSTRAINT "judgment_question_interview_question_id_fkey" FOREIGN KEY ("interview_question_id") REFERENCES "interview_question"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "judgment_interview" ADD CONSTRAINT "judgment_interview_interview_id_fkey" FOREIGN KEY ("interview_id") REFERENCES "interview"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

ALTER TABLE "metric" ADD CONSTRAINT "metric_interview_id_fkey" FOREIGN KEY ("interview_id") REFERENCES "interview"("id") ON DELETE SET NULL ON UPDATE CASCADE;
