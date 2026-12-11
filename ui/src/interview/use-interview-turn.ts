import { useCallback, useMemo, useReducer } from "react";
import type { InterviewPhase, InterviewQuestion } from "./types";

interface TurnState {
  index: number;
  phase: InterviewPhase;
}

type TurnAction = { type: "begin" } | { type: "halt" } | { type: "finish"; total: number };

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
  if (state.phase !== "recording") return state;
  if (state.index + 1 >= action.total) return { index: state.index, phase: "complete" };
  return { index: state.index + 1, phase: "reading" };
}

export function useInterviewTurn(questions: readonly InterviewQuestion[]) {
  const ordered = useMemo(() => sortQuestions(questions), [questions]);
  const [state, dispatch] = useReducer(reduceTurn, ordered.length, createTurn);

  const begin = useCallback(() => dispatch({ type: "begin" }), []);
  const halt = useCallback(() => dispatch({ type: "halt" }), []);
  const finish = useCallback(
    () => dispatch({ type: "finish", total: ordered.length }),
    [ordered.length],
  );

  const current = state.phase === "complete" ? undefined : ordered[state.index];

  return {
    phase: state.phase,
    current,
    turnNumber: state.index + 1,
    total: ordered.length,
    begin,
    halt,
    finish,
  };
}
