import { PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();

const ROLES = [
  { id: "1c0e5f47-4b7d-4e1a-9c3f-6f1c0a2e8d2a", name: "Frontend Developer" },
  { id: "2d1f6a58-5c8e-4f2b-8d4e-7a2b1c3d4e5f", name: "Backend Developer" },
  { id: "3e2a7b69-6d9f-4a3c-9e5f-8b3c2d4e5f60", name: "Full Stack Developer" },
  { id: "4f3b8c7a-7e0a-4b4d-af60-9c4d3e5f6071", name: "ML Engineer" },
  { id: "5a4c9d8b-8f1b-4c5e-b071-ad5e4f607182", name: "DevOps Engineer" },
  { id: "6b5dae9c-902c-4d6f-8172-be6f50718293", name: "Data Scientist" },
  { id: "7c6ebfad-a13d-4e70-9273-cf70618293a4", name: "QA Engineer" },
] as const;

async function seedRoles(): Promise<void> {
  for (const role of ROLES) {
    await prisma.role.upsert({
      where: { id: role.id },
      update: { name: role.name },
      create: { id: role.id, name: role.name },
    });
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
