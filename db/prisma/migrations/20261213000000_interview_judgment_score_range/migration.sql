ALTER TABLE "judgment_interview"
    DROP CONSTRAINT "judgment_interview_score_check",
    ADD CONSTRAINT "judgment_interview_score_check"
        CHECK ("score" BETWEEN 0 AND 100);
