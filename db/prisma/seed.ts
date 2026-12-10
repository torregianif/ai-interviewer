import { PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();

type BankQuestionSeed = {
  id: string;
  position: number;
  text: string;
  rubric: string;
};

type RoleSeed = {
  id: string;
  name: string;
  questions: readonly BankQuestionSeed[];
};

const ROLES: readonly RoleSeed[] = [
  {
    id: "1c0e5f47-4b7d-4e1a-9c3f-6f1c0a2e8d2a",
    name: "Frontend Developer",
    questions: [
      {
        id: "11111111-0001-4000-8000-000000000001",
        position: 1,
        text: "How do you stop a React component from re-rendering on every parent render?",
        rubric: "Mentions memo, useMemo, useCallback, or moving state down, and when that work is unnecessary.",
      },
      {
        id: "11111111-0001-4000-8000-000000000002",
        position: 2,
        text: "A button click fails. How do you show that to the user?",
        rubric: "Shows a visible error, not only a console log, and gives the user a way to retry.",
      },
      {
        id: "11111111-0001-4000-8000-000000000003",
        position: 3,
        text: "What is the difference between a controlled and an uncontrolled input?",
        rubric: "Controlled value lives in React state. Uncontrolled value is read from the DOM.",
      },
    ],
  },
  {
    id: "2d1f6a58-5c8e-4f2b-8d4e-7a2b1c3d4e5f",
    name: "Backend Developer",
    questions: [
      {
        id: "22222222-0002-4000-8000-000000000001",
        position: 1,
        text: "Where do you check that a request is allowed to read a record?",
        rubric: "Checks authorization on the server. Hiding a button is not enough.",
      },
      {
        id: "22222222-0002-4000-8000-000000000002",
        position: 2,
        text: "A query gets slower as the table grows. What do you look at first?",
        rubric: "Looks at the query plan or indexes before adding hardware.",
      },
      {
        id: "22222222-0002-4000-8000-000000000003",
        position: 3,
        text: "Two inserts must both succeed. How do you avoid saving only one?",
        rubric: "Uses a transaction and rolls both back when either insert fails.",
      },
    ],
  },
  {
    id: "3e2a7b69-6d9f-4a3c-9e5f-8b3c2d4e5f60",
    name: "Full Stack Developer",
    questions: [
      {
        id: "33333333-0003-4000-8000-000000000001",
        position: 1,
        text: "The API returns 201, but the page still shows the old list. What do you update?",
        rubric: "Refetches or updates client state after the mutation.",
      },
      {
        id: "33333333-0003-4000-8000-000000000002",
        position: 2,
        text: "How do you keep the form rules and the API rules from drifting apart?",
        rubric: "Shares one schema or the same limits on both sides.",
      },
      {
        id: "33333333-0003-4000-8000-000000000003",
        position: 3,
        text: "A page needs data from two endpoints. How do you load it?",
        rubric: "Loads them in parallel or through one response, and shows a loading state.",
      },
    ],
  },
  {
    id: "4f3b8c7a-7e0a-4b4d-af60-9c4d3e5f6071",
    name: "ML Engineer",
    questions: [
      {
        id: "44444444-0004-4000-8000-000000000001",
        position: 1,
        text: "Training accuracy is high and validation accuracy is low. What is happening?",
        rubric: "Identifies overfitting and names one remedy, such as more data, regularization, or a simpler model.",
      },
      {
        id: "44444444-0004-4000-8000-000000000002",
        position: 2,
        text: "Why split the data into train and test before fitting?",
        rubric: "The test set stays unseen, so the score is not memorization.",
      },
      {
        id: "44444444-0004-4000-8000-000000000003",
        position: 3,
        text: "A feature is missing in production but was always present in training. What breaks?",
        rubric: "Names train-serve skew and a check or default before scoring.",
      },
    ],
  },
  {
    id: "5a4c9d8b-8f1b-4c5e-b071-ad5e4f607182",
    name: "DevOps Engineer",
    questions: [
      {
        id: "55555555-0005-4000-8000-000000000001",
        position: 1,
        text: "A deploy succeeded and the site is down. What do you check first?",
        rubric: "Checks the new version's health and logs, and can roll back.",
      },
      {
        id: "55555555-0005-4000-8000-000000000002",
        position: 2,
        text: "Why keep secrets out of the image?",
        rubric: "Images are copied and logged. Secrets are injected at run time.",
      },
      {
        id: "55555555-0005-4000-8000-000000000003",
        position: 3,
        text: "Two containers need the database to be ready. How do you order startup?",
        rubric: "Uses a health check or retry, not only a fixed sleep.",
      },
    ],
  },
  {
    id: "6b5dae9c-902c-4d6f-8172-be6f50718293",
    name: "Data Scientist",
    questions: [
      {
        id: "66666666-0006-4000-8000-000000000001",
        position: 1,
        text: "A metric went up after a change. How do you tell whether the change caused it?",
        rubric: "Compares against a held-out group or period. The raw increase is not enough.",
      },
      {
        id: "66666666-0006-4000-8000-000000000002",
        position: 2,
        text: "Most rows are negative and few are positive. What is wrong with judging the model by accuracy?",
        rubric: "Accuracy can look high while missing the rare class. Mentions precision, recall, or a balanced sample.",
      },
      {
        id: "66666666-0006-4000-8000-000000000003",
        position: 3,
        text: "When is dropping rows with missing values a bad idea?",
        rubric: "The fact that a value is missing may matter, or dropping rows may bias what remains.",
      },
    ],
  },
  {
    id: "7c6ebfad-a13d-4e70-9273-cf70618293a4",
    name: "QA Engineer",
    questions: [
      {
        id: "77777777-0007-4000-8000-000000000001",
        position: 1,
        text: "A bug appears only after two quick submits. How do you test it?",
        rubric: "Sends two overlapping requests and expects a single stored result.",
      },
      {
        id: "77777777-0007-4000-8000-000000000002",
        position: 2,
        text: "What belongs in a regression test instead of a one-off check?",
        rubric: "A user path that already broke, run again so a later change cannot undo the fix quietly.",
      },
      {
        id: "77777777-0007-4000-8000-000000000003",
        position: 3,
        text: "The API returns 404 for a missing record and 400 for a bad id. Why test both?",
        rubric: "They are different failures, and the client must not treat them as the same.",
      },
    ],
  },
];

async function seedRoles(): Promise<void> {
  for (const role of ROLES) {
    await prisma.role.upsert({
      where: { id: role.id },
      update: { name: role.name },
      create: { id: role.id, name: role.name },
    });

    for (const question of role.questions) {
      await prisma.bankQuestion.upsert({
        where: { id: question.id },
        update: {
          roleId: role.id,
          position: question.position,
          text: question.text,
          rubric: question.rubric,
        },
        create: {
          id: question.id,
          roleId: role.id,
          position: question.position,
          text: question.text,
          rubric: question.rubric,
        },
      });
    }
  }
}

async function main(): Promise<void> {
  await prisma.appSettings.upsert({
    where: { id: 1 },
    update: {},
    create: {
      id: 1,
      questionLimit: 10,
      answerTimeSeconds: 60,
      maxFollowUps: 1,
    },
  });
  await seedRoles();
}

main()
  .catch((error: unknown) => {
    console.error(error);
    process.exitCode = 1;
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
