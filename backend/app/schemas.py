from pydantic import BaseModel, Field
from typing import Literal


class TimeComplexity(BaseModel):
    best_case: str
    average_case: str
    worst_case: str
    explanation: str
    confidence: float = Field(ge=0, le=1)


class SpaceComplexity(BaseModel):
    auxiliary_space: str
    output_space: str
    input_space: str
    explanation: str
    confidence: float = Field(ge=0, le=1)


class AlgorithmPattern(BaseModel):
    name: str
    description: str
    line: int | None = None


class FunctionComplexity(BaseModel):
    name: str
    line: int
    time_complexity: TimeComplexity
    space_complexity: SpaceComplexity
    algorithm_patterns: list[AlgorithmPattern] = Field(default_factory=list)


class ComplexityAnalysis(BaseModel):
    time_complexity: TimeComplexity
    space_complexity: SpaceComplexity
    algorithm_patterns: list[AlgorithmPattern] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    optimization_observations: list[str] = Field(default_factory=list)
    functions: list[FunctionComplexity] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class ReviewRequest(BaseModel):
    code: str = Field(min_length=1)

    language: Literal[
        "python",
        "javascript",
        "typescript",
        "java",
    ] = "python"

    filename: str = "main.py"
    include_ai: bool = False

    ai_provider: Literal["groq", "gemini"] = "groq"


class ComplexityRequest(BaseModel):
    code: str = Field(min_length=1)
    language: Literal["python", "javascript", "typescript", "java"] = "python"


class CodeGenerationRequest(BaseModel):
    goal: str = Field(min_length=5, max_length=12000)
    source_code: str = Field(default="", max_length=30000)
    language: Literal["python", "javascript", "typescript", "java"] = "python"


class GeneratedCodeVariant(BaseModel):
    strategy: Literal["brute_force", "better", "optimal"]
    code: str = Field(min_length=1)
    explanation: str
    time_complexity: str
    space_complexity: str
    tradeoffs: str
    assumptions: list[str] = Field(default_factory=list)
    complexity_analysis: ComplexityAnalysis


class CodeGenerationResult(BaseModel):
    variants: list[GeneratedCodeVariant] = Field(min_length=3, max_length=3)
    limitations: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    id: str
    source: str
    category: str

    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ]

    title: str
    message: str
    line: int | None = None
    suggestion: str | None = None
    confidence: float = 0.8


class ReviewResult(BaseModel):
    id: str
    filename: str
    language: str
    created_at: str
    quality_score: int
    summary: str
    findings: list[Finding]
    metrics: dict
    ai_summary: str | None = None
    complexity_analysis: ComplexityAnalysis | None = None