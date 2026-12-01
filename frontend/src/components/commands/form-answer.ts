// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The answer of a write goes to the form that asked it (US-3830): a command whose write outlives
 * its form — closed, then opened again — must not close the new form on a success, and must not
 * lose a refusal that came while no form was open. Pure functions over the small state the command
 * keeps in a ref; the command only applies what they say.
 */

/**
 * Which form is open, by its number (none when closed), and what a closed form has not told yet.
 */
export interface FormAnswers {
  /** The number of the form open, 0 when closed. */
  readonly shown: number;
  /** How many forms have been opened. */
  readonly opened: number;
  /** A refusal came while the form was closed, and has not been told. */
  readonly unseen: boolean;
}

/** The state of a command whose form was never opened. */
export const NO_FORM: FormAnswers = { shown: 0, opened: 0, unseen: false };

/** The form that a write is made from: its number, which the write carries to its answer. */
export function askedBy(state: FormAnswers): number {
  return state.shown;
}

/**
 * The form opened: the next number; `forget` says to drop the refusal told before, as a form
 * mounted anew.
 */
export function openForm(state: FormAnswers): { state: FormAnswers; forget: boolean } {
  const opened = state.opened + 1;
  return { state: { shown: opened, opened, unseen: false }, forget: !state.unseen };
}

/** The form closed. */
export function closeForm(state: FormAnswers): FormAnswers {
  return { ...state, shown: 0 };
}

/** What the command does with the answer of a write asked by the form `asked`. */
export interface AnswerTo {
  readonly state: FormAnswers;
  /** Close the form: the answer is a success, and the form that asked is the one still open. */
  readonly close: boolean;
  /** Tell the refusal apart, by the bar: no form is open to say it, and it is kept for the next. */
  readonly note: boolean;
}

/** Where the answer of a write goes, a success (`done`) or a refusal. */
export function answerTo(state: FormAnswers, asked: number, done: boolean): AnswerTo {
  if (done) {
    return { state, close: state.shown === asked, note: false };
  }
  if (state.shown === 0) {
    return { state: { ...state, unseen: true }, close: false, note: true };
  }
  return { state, close: false, note: false };
}
