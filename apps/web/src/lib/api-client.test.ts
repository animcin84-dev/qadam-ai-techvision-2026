import { afterEach, describe, expect, it, vi } from "vitest";

import { uploadContract } from "@/lib/api-client";

describe("uploadContract", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("posts the file as multipart form data", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          analysis_id: "9f63ee97-e132-4a69-a2df-a66bbdd4b369",
          access_token: "private-token-with-enough-entropy",
          status: "completed",
        }),
        { status: 202, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["contract"], "contract.pdf", { type: "application/pdf" });

    const result = await uploadContract(file);

    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/analyses");
    expect(options.method).toBe("POST");
    expect(options.body).toBeInstanceOf(FormData);
    expect((options.body as FormData).get("file")).toBe(file);
    expect(options.headers).toBeUndefined();
    expect(result.analysisId).toBe("9f63ee97-e132-4a69-a2df-a66bbdd4b369");
  });

  it("turns problem details into a safe typed error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            type: "https://qadam.ai/problems/unsupported_type",
            title: "Файл не принят",
            status: 415,
            detail: "Поддерживаются только PDF и DOCX.",
            code: "unsupported_type",
          }),
          { status: 415, headers: { "Content-Type": "application/problem+json" } },
        ),
      ),
    );

    await expect(
      uploadContract(new File(["x"], "notes.txt", { type: "text/plain" })),
    ).rejects.toEqual(
      expect.objectContaining({
        code: "unsupported_type",
        message: "Поддерживаются только PDF и DOCX.",
      }),
    );
  });
});
