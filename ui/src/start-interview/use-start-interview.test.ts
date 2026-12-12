import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { interviewSubmitError } from "./use-start-interview";

function responseError(data: unknown, status: number): AxiosError {
  const error = new AxiosError("Request failed");
  error.response = {
    data,
    status,
    statusText: "",
    headers: {},
    config: { headers: new AxiosHeaders() },
  };
  return error;
}

describe("interviewSubmitError", () => {
  it("returns the API detail", () => {
    const error = responseError(
      {
        detail: "The selected role does not exist.",
        errorCode: "ROLE_NOT_FOUND",
        retryable: false,
      },
      404,
    );

    expect(interviewSubmitError(error)).toBe("The selected role does not exist.");
  });

  it("ignores a validation detail list", () => {
    const error = responseError({ detail: [{ msg: "invalid" }] }, 422);

    expect(interviewSubmitError(error)).toBe("Could not start the interview. Try again.");
  });

  it("falls back when the request never reached the API", () => {
    expect(interviewSubmitError(new AxiosError("Network Error"))).toBe(
      "Could not start the interview. Try again.",
    );
  });
});
