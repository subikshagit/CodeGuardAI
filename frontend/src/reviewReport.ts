export type TimeComplexity = {
  best_case: string;
  average_case: string;
  worst_case: string;
  explanation: string;
  confidence: number;
};

export type SpaceComplexity = {
  auxiliary_space: string;
  output_space: string;
  input_space: string;
  explanation: string;
  confidence: number;
};

export type AlgorithmPattern = {
  name: string;
  description: string;
  line?: number | null;
};

export type FunctionComplexity = {
  name: string;
  line: number;
  time_complexity: TimeComplexity;
  space_complexity: SpaceComplexity;
  algorithm_patterns: AlgorithmPattern[];
};

export type ComplexityAnalysis = {
  time_complexity: TimeComplexity;
  space_complexity: SpaceComplexity;
  algorithm_patterns: AlgorithmPattern[];
  limitations: string[];
  optimization_observations: string[];
  functions: FunctionComplexity[];
  confidence: number;
};

export type SavedReview = {
  user_name?: string; user_email?: string | null;
  id: string; filename: string; language: string; created_at: string;
  quality_score: number; summary: string; ai_summary?: string | null;
  complexity_analysis?: ComplexityAnalysis | null;
  metrics?: { analysis_mode?: string; lines_of_code?: number };
  findings: { id: string; title: string; severity: string; source: string;
    category: string; message: string; line?: number | null; suggestion?: string | null }[];
};

export function formatReviewReport(review: SavedReview): string {
  return [
    "CODEGUARD AI — CODE REVIEW REPORT", "",
    `File: ${review.filename}`, `Language: ${review.language}`,
    `Reviewed: ${review.created_at}`, `Review ID: ${review.id}`,
    `Quality score: ${review.quality_score}/100`,
    `Analysis mode: ${review.metrics?.analysis_mode || "Not recorded"}`,
    ...(review.complexity_analysis ? [
      "", "COMPLEXITY ANALYSIS",
      `Time: best ${review.complexity_analysis.time_complexity.best_case}, average ${review.complexity_analysis.time_complexity.average_case}, worst ${review.complexity_analysis.time_complexity.worst_case}`,
      `Auxiliary space: ${review.complexity_analysis.space_complexity.auxiliary_space} (output ${review.complexity_analysis.space_complexity.output_space})`,
      `Confidence: ${Math.round(review.complexity_analysis.confidence * 100)}%`,
      review.complexity_analysis.time_complexity.explanation,
      ...review.complexity_analysis.algorithm_patterns.flatMap(pattern => [
        `Pattern: ${pattern.name}${pattern.line != null ? ` (line ${pattern.line})` : ""}`,
        pattern.description,
      ]),
      ...review.complexity_analysis.optimization_observations.map(item => `Optimization: ${item}`),
      ...review.complexity_analysis.limitations.map(item => `Limitation: ${item}`),
    ] : []),
    `Findings: ${review.findings.length}`, "", "SUMMARY", review.summary,
    ...(review.ai_summary ? ["", "AI SUMMARY", review.ai_summary] : []),
    "", "FINDINGS",
    ...(review.findings.length ? review.findings.flatMap((finding, index) => [
      "", `${index + 1}. [${finding.severity.toUpperCase()}] ${finding.title}`,
      `Source: ${finding.source} | Category: ${finding.category}`,
      ...(finding.line != null ? [`Line: ${finding.line}`] : []),
      finding.message,
      ...(finding.suggestion ? [`Suggestion: ${finding.suggestion}`] : []),
    ]) : ["No findings were recorded."]),
    "", "Quality scores are heuristic and do not guarantee correctness or security.", "",
  ].join("\n");
}

export function downloadReviewReport(review: SavedReview) {
  const url = URL.createObjectURL(new Blob([formatReviewReport(review)], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  const filename = review.filename.replace(/[^a-zA-Z0-9._-]/g, "_").slice(0, 100) || "code";
  link.href = url;
  link.download = `${filename}-review-${review.id.replace(/[^a-zA-Z0-9-]/g, "").slice(0, 8)}.txt`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
