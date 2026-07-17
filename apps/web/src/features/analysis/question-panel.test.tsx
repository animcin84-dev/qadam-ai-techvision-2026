import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { QuestionPanel } from "@/features/analysis/question-panel";
import type { QuestionAnswer } from "@/lib/api-client";

const citedAnswer: QuestionAnswer = {
  answer: "По договору срок возврата депозита не указан.",
  supported: true,
  citations: [
    {
      sourceId: "civil-552",
      sourceTitle: "Гражданский кодекс Республики Казахстан",
      reference: "Статья 552",
      url: "https://adilet.zan.kz/rus/docs/K990000409_",
      excerpt: "Официальный фрагмент",
    },
  ],
};

describe("QuestionPanel", () => {
  it("offers focused suggested questions", async () => {
    const user = userEvent.setup();
    render(<QuestionPanel analysisId="analysis-1" onAsk={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "Когда вернут депозит?" }));

    expect(screen.getByLabelText("Вопрос по договору")).toHaveValue("Когда вернут депозит?");
    expect(screen.getByRole("button", { name: "Кто оплачивает ремонт?" })).toBeVisible();
  });

  it("keeps the submit label while pending and renders a cited answer", async () => {
    const user = userEvent.setup();
    let resolve: (answer: QuestionAnswer) => void = () => undefined;
    const pending = new Promise<QuestionAnswer>((done) => {
      resolve = done;
    });
    render(<QuestionPanel analysisId="analysis-1" onAsk={() => pending} />);
    await user.type(screen.getByLabelText("Вопрос по договору"), "Когда вернут депозит?");
    await user.click(screen.getByRole("button", { name: "Получить ответ" }));

    expect(screen.getByRole("button", { name: "Получить ответ" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(screen.getByRole("status")).toHaveTextContent("Ищем ответ");

    resolve(citedAnswer);
    expect(await screen.findByText(citedAnswer.answer)).toBeVisible();
    expect(screen.getByRole("link", { name: /Статья 552/ })).toHaveAttribute(
      "href",
      "https://adilet.zan.kz/rus/docs/K990000409_",
    );
  });

  it("clearly refuses an unsupported answer", async () => {
    const user = userEvent.setup();
    render(
      <QuestionPanel
        analysisId="analysis-1"
        onAsk={vi.fn().mockResolvedValue({
          answer: "Не могу подтвердить ответ материалами договора.",
          supported: false,
          citations: [],
        })}
      />,
    );
    await user.type(screen.getByLabelText("Вопрос по договору"), "Какие акции купить?");
    await user.click(screen.getByRole("button", { name: "Получить ответ" }));

    expect(await screen.findByText(/Не могу подтвердить/)).toBeVisible();
    expect(screen.getByText("Недостаточно данных в договоре")).toBeVisible();
  });

  it("recovers after a network error", async () => {
    const user = userEvent.setup();
    const onAsk = vi.fn().mockRejectedValueOnce(new Error("offline")).mockResolvedValue(citedAnswer);
    render(<QuestionPanel analysisId="analysis-1" onAsk={onAsk} />);
    await user.type(screen.getByLabelText("Вопрос по договору"), "Когда вернут депозит?");

    await user.click(screen.getByRole("button", { name: "Получить ответ" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Не удалось получить ответ");
    await user.click(screen.getByRole("button", { name: "Получить ответ" }));

    expect(await screen.findByText(citedAnswer.answer)).toBeVisible();
    expect(onAsk).toHaveBeenCalledTimes(2);
  });
});
