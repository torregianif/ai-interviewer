import { defineConfig } from "orval";

export default defineConfig({
  interviewer: {
    input: {
      target: "../api/openapi.json",
    },
    output: {
      target: "./src/api/generated/api.ts",
      schemas: "./src/api/generated/models",
      mode: "tags-split",
      client: "react-query",
      httpClient: "axios",
      clean: true,
      override: {
        mutator: {
          path: "./src/api/mutator/custom-instance.ts",
          name: "customInstance",
        },
      },
    },
  },
});
