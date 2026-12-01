// Dataset examples shipped in public/examples (made by demo/export_examples.py).

export type ExampleDataset = 'vqarad' | 'slake';

export interface Example {
  id: string;
  dataset: ExampleDataset;
  image: string;              // relative to /examples/
  question: string;
  answer: string;             // the dataset's own label
  answer_type: 'OPEN' | 'CLOSED';
  tag?: string;
}

const DATASETS: readonly string[] = ['vqarad', 'slake'];

// Entries that do not fit are dropped, so a hand-edited file cannot break the page.
export function parseExamples(data: unknown): Example[] {
  if (!Array.isArray(data)) return [];
  return data.filter(
    (e): e is Example =>
      typeof e === 'object' && e !== null &&
      typeof e.id === 'string' && DATASETS.includes(e.dataset) &&
      typeof e.image === 'string' && !e.image.includes('..') &&
      typeof e.question === 'string' && e.question.trim() !== '' &&
      typeof e.answer === 'string' &&
      (e.answer_type === 'OPEN' || e.answer_type === 'CLOSED') &&
      (e.tag === undefined || typeof e.tag === 'string'),
  );
}

// The dataset label only answers the example's own question: an edited question has no reference.
export function referenceFor(example: Example | null, question: string): Example | null {
  return example && example.question.trim() === question.trim() ? example : null;
}
