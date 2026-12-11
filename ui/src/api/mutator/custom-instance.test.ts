import { AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { withoutMultipartContentType } from "./custom-instance";

describe("withoutMultipartContentType", () => {
  it("drops the multipart content type so the browser can set the boundary", () => {
    const body = new FormData();
    body.append("audio", new Blob(["clip"], { type: "audio/webm" }));
    const request = withoutMultipartContentType({
      url: "/interviews/1/questions/2/answer",
      method: "POST",
      headers: { "Content-Type": "multipart/form-data" },
      data: body,
    });

    expect(AxiosHeaders.from(request.headers as Parameters<typeof AxiosHeaders.from>[0]).has("Content-Type")).toBe(
      false,
    );
    expect(request.data).toBe(body);
  });

  it("leaves a json content type in place", () => {
    const request = withoutMultipartContentType({
      url: "/interviews",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      data: { firstName: "Ada" },
    });

    expect(request.headers).toEqual({ "Content-Type": "application/json" });
  });
});
