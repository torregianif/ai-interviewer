import type { CreateInterviewResponse } from "../api/generated/models";

type CreatedInterviewProps = {
  interview: CreateInterviewResponse;
};

export function CreatedInterview({ interview }: CreatedInterviewProps) {
  const questions = [...interview.questions].sort((left, right) => left.position - right.position);
  const questionLabel = questions.length === 1 ? "question" : "questions";
  const followUpLabel = interview.maxFollowUps === 1 ? "follow-up" : "follow-ups";

  return (
    <div className="flex flex-col gap-6">
      <p className="text-base leading-relaxed">
        Your interview is ready. You have {questions.length} {questionLabel},{" "}
        {interview.answerTimeSeconds} seconds for each answer, and up to {interview.maxFollowUps}{" "}
        {followUpLabel}.
      </p>
      <ol className="flex list-decimal flex-col gap-3 pl-5 text-sm leading-relaxed">
        {questions.map((question) => (
          <li key={question.id}>{question.text}</li>
        ))}
      </ol>
    </div>
  );
}
