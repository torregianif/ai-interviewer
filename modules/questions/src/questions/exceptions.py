"""Exceptions raised by the questions module."""


class InvalidQuestionInput(ValueError):
    """The role, skills, or question limit inputs are invalid."""


class QuestionProviderError(RuntimeError):
    """The LLM provider is misconfigured or could not return a usable response."""


class InvalidQuestionResponse(ValueError):
    """Base class for violations of the generated questions contract."""


class QuestionStructureError(InvalidQuestionResponse):
    """The LLM response has invalid JSON, missing/extra keys, or wrong field types."""


class QuestionSemanticError(InvalidQuestionResponse):
    """A field has the expected type but invalid content (e.g., blank or duplicate)."""


class QuestionBusinessRuleError(InvalidQuestionResponse):
    """The generated questions violate a business rule (e.g., wrong question count)."""
