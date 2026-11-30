// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { answerTo, askedBy, closeForm, NO_FORM, openForm } from "./form-answer";

describe("the answer of a write goes to the form that asked it", () => {
  it("closes the form that asked on a success [US-3830]", () => {
    const { state } = openForm(NO_FORM);
    expect(answerTo(state, askedBy(state), true).close).toBe(true);
  });

  it("does not close a form opened again since the write was asked, on a success [US-3830]", () => {
    const first = openForm(NO_FORM).state;
    const asked = askedBy(first);
    const second = openForm(closeForm(first)).state;
    const answer = answerTo(second, asked, true);
    expect(answer.close).toBe(false);
    expect(answer.state).toEqual(second);
    // A success arrived with no form open closes nothing either.
    expect(answerTo(closeForm(first), asked, true).close).toBe(false);
  });

  it("keeps a refusal that came while the form was closed, and tells it when it opens again [US-3830]", () => {
    const first = openForm(NO_FORM).state;
    const closed = closeForm(first);
    const answer = answerTo(closed, askedBy(first), false);
    expect(answer.note).toBe(true);
    expect(answer.state.unseen).toBe(true);
    // Opened again, the refusal is not dropped, and is told once.
    const reopened = openForm(answer.state);
    expect(reopened.forget).toBe(false);
    expect(reopened.state.unseen).toBe(false);
    expect(openForm(closeForm(reopened.state)).forget).toBe(true);
  });

  it("leaves to the open form the refusal of a write it asked [US-3830]", () => {
    const { state } = openForm(NO_FORM);
    const answer = answerTo(state, askedBy(state), false);
    expect(answer).toEqual({ state, close: false, note: false });
  });
});
