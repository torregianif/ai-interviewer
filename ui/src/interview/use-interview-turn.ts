import { useCallback, useMemo, useReducer } from "react";
import type { InterviewPhase, InterviewQuestion } from "./types";

interface TurnState {
  index: number;
  phase: InterviewPhase;
}

type TurnAction =
  | { type: "begin" }
  | { type: "halt" }
  | { type: "submit" }
  | { type: "abandon" }
  | { type: "reject" }
  | { type: "advance"; total: number }
  | { type: "end" };

function sortQuestions(questions: readonly InterviewQuestion[]): InterviewQuestion[] {
  return [...questions].sort((left, right) => left.position - right.position);
}

function createTurn(total: number): TurnState {
  return { index: 0, phase: total === 0 ? "complete" : "reading" };
}

function reduceTurn(state: TurnState, action: TurnAction): TurnState {
  if (action.type === "begin") {
    if (state.phase !== "reading") return state;
    return { index: state.index, phase: "recording" };
  }
  if (action.type === "halt") {
    if (state.phase !== "recording") return state;
    return { index: state.index, phase: "reading" };
  }
  if (action.type === "submit") {
    if (state.phase !== "recording" && state.phase !== "submit-error") return state;
    return { index: state.index, phase: "submitting" };
  }
  if (action.type === "abandon") {
    if (state.phase !== "submitting" && state.phase !== "submit-error") return state;
    return { index: state.index, phase: "reading" };
  }
  if (action.type === "reject") {
    if (state.phase !== "submitting") return state;
    return { index: state.index, phase: "submit-error" };
  }
  if (state.phase !== "submitting") return state;
  if (action.type === "end" || state.index + 1 >= action.total) {
    return { index: state.index, phase: "complete" };
  }
  return { index: state.index + 1, phase: "reading" };
}

export function useInterviewTurn(questions: readonly InterviewQuestion[]) {
  const ordered = useMemo(() => sortQuestions(questions), [questions]);
  const [state, dispatch] = useReducer(reduceTurn, ordered.length, createTurn);

  const begin = useCallback(() => dispatch({ type: "begin" }), []);
  const halt = useCallback(() => dispatch({ type: "halt" }), []);
  const submit = useCallback(() => dispatch({ type: "submit" }), []);
  const abandon = useCallback(() => dispatch({ type: "abandon" }), []);
  const reject = useCallback(() => dispatch({ type: "reject" }), []);
  const advance = useCallback(
    () => dispatch({ type: "advance", total: ordered.length }),
    [ordered.length],
  );
  const end = useCallback(() => dispatch({ type: "end" }), []);

  const current = state.phase === "complete" ? undefined : ordered[state.index];

  return {
    phase: state.phase,
    current,
    turnNumber: state.index + 1,
    total: ordered.length,
    begin,
    halt,
    submit,
    abandon,
    reject,
    advance,
    end,
  };
}
