export enum EvaluationOperation {
  QUESTION = "question",
  INTERVIEW_SUMMARY = "interview_summary",
}

export enum EvaluationStatus {
  SUCCEEDED = "succeeded",
  VALIDATION_FAILED = "validation_failed",
  PROVIDER_FAILED = "provider_failed",
  INPUT_FAILED = "input_failed",
  INTERNAL_ERROR = "internal_error",
}

export const EVALUATION_OPERATION_LABEL: Record<EvaluationOperation, string> = {
  [EvaluationOperation.QUESTION]: "Question",
  [EvaluationOperation.INTERVIEW_SUMMARY]: "Interview summary",
};

export const EVALUATION_OPERATION_LABEL_ES: Record<EvaluationOperation, string> = {
  [EvaluationOperation.QUESTION]: "Pregunta",
  [EvaluationOperation.INTERVIEW_SUMMARY]: "Resumen de entrevista",
};

export const EVALUATION_STATUS_LABEL: Record<EvaluationStatus, string> = {
  [EvaluationStatus.SUCCEEDED]: "Succeeded",
  [EvaluationStatus.VALIDATION_FAILED]: "Validation failed",
  [EvaluationStatus.PROVIDER_FAILED]: "Provider failed",
  [EvaluationStatus.INPUT_FAILED]: "Input failed",
  [EvaluationStatus.INTERNAL_ERROR]: "Internal error",
};

export const EVALUATION_STATUS_LABEL_ES: Record<EvaluationStatus, string> = {
  [EvaluationStatus.SUCCEEDED]: "Exitosa",
  [EvaluationStatus.VALIDATION_FAILED]: "Validación fallida",
  [EvaluationStatus.PROVIDER_FAILED]: "Proveedor fallido",
  [EvaluationStatus.INPUT_FAILED]: "Entrada fallida",
  [EvaluationStatus.INTERNAL_ERROR]: "Error interno",
};

export const EVALUATION_STATUS_ORDER: EvaluationStatus[] = [
  EvaluationStatus.SUCCEEDED,
  EvaluationStatus.VALIDATION_FAILED,
  EvaluationStatus.PROVIDER_FAILED,
  EvaluationStatus.INPUT_FAILED,
  EvaluationStatus.INTERNAL_ERROR,
];

export const EVALUATION_STATUS_BAR_CLASS: Record<EvaluationStatus, string> = {
  [EvaluationStatus.SUCCEEDED]: "bg-accent",
  [EvaluationStatus.VALIDATION_FAILED]: "bg-accent/40",
  [EvaluationStatus.PROVIDER_FAILED]: "bg-danger",
  [EvaluationStatus.INPUT_FAILED]: "bg-muted",
  [EvaluationStatus.INTERNAL_ERROR]: "bg-ink",
};

export function isEvaluationStatus(value: string): value is EvaluationStatus {
  return Object.values(EvaluationStatus).includes(value as EvaluationStatus);
}

export function isEvaluationOperation(value: string): value is EvaluationOperation {
  return Object.values(EvaluationOperation).includes(value as EvaluationOperation);
}

export function evaluationStatusLabel(value: string): string {
  return isEvaluationStatus(value) ? EVALUATION_STATUS_LABEL[value] : value;
}

export function evaluationOperationLabel(value: string): string {
  return isEvaluationOperation(value) ? EVALUATION_OPERATION_LABEL[value] : value;
}
