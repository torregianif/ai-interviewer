CREATE TABLE evaluation_metric (
    id UUID PRIMARY KEY,
    interview_id UUID NOT NULL REFERENCES interview(id) ON DELETE CASCADE ON UPDATE CASCADE,
    question_id UUID NOT NULL REFERENCES interview_question(id) ON DELETE CASCADE ON UPDATE CASCADE,
    client_turn_id UUID NOT NULL,
    audio_sha256 TEXT NOT NULL,
    prior_turn_ids JSON NOT NULL,
    operation TEXT NOT NULL,
    status TEXT NOT NULL,
    elapsed_us BIGINT NOT NULL,
    prompt_version TEXT,
    input_error_code TEXT,
    created_at TIMESTAMPTZ(6) NOT NULL,
    CONSTRAINT evaluation_metric_elapsed_check CHECK (elapsed_us >= 0),
    CONSTRAINT evaluation_metric_operation_check CHECK (operation IN ('question', 'interview_summary')),
    CONSTRAINT evaluation_metric_status_check CHECK (
        status IN ('succeeded', 'validation_failed', 'provider_failed', 'input_failed', 'internal_error')
    )
);

CREATE INDEX evaluation_metric_interview_created_idx ON evaluation_metric (interview_id, created_at, id);
CREATE INDEX evaluation_metric_submission_idx ON evaluation_metric (interview_id, client_turn_id);

CREATE TABLE evaluation_attempt_metric (
    evaluation_id UUID NOT NULL REFERENCES evaluation_metric(id) ON DELETE CASCADE ON UPDATE CASCADE,
    number INTEGER NOT NULL,
    detail JSON NOT NULL,
    PRIMARY KEY (evaluation_id, number),
    CONSTRAINT evaluation_attempt_metric_number_check CHECK (number > 0)
);
