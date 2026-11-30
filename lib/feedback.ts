// One line of logs/feedback.jsonl, or null when the request lacks a field.

export function feedbackRecord(body: Record<string, unknown>, ts: string) {
  const { dataset, method, vote, question, answer } = body;
  if (!dataset || !method || vote === undefined || !question || !answer) return null;
  return { ts, dataset, method, vote, question, answer };
}
