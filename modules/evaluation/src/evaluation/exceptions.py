"""Exceptions raised by the evaluation module."""


class InvalidEvaluationInput(ValueError):
    """The question, rubric, or answer transcripts are invalid."""


class EvaluationProviderError(RuntimeError):
    """The provider could not return a usable response."""


class InvalidEvaluationResponse(ValueError):
    """Base class for violations of the judgment contract."""


class EvaluationStructureError(InvalidEvaluationResponse):
    """The judgment has invalid JSON, fields, or field types."""


class EvaluationSemanticError(InvalidEvaluationResponse):
    """A field has the expected type but invalid content, such as a blank summary."""


class EvaluationBusinessRuleError(InvalidEvaluationResponse):
    """The judgment violates a scoring rule, such as the allowed score range."""