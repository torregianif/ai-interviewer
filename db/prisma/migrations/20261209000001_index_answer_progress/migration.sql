CREATE INDEX "interview_question_interview_position_idx" ON "interview_question" ("interview_id", "position", "id");
CREATE INDEX "interview_turn_question_sequence_idx" ON "interview_turn" ("interview_question_id", "sequence");
