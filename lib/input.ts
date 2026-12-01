// What the case input accepts, and why it may refuse.

// The deployed server limits the request size, and the image grows when sent as base64.
export const MAX_IMAGE_BYTES = 3 * 1024 * 1024;

export function fileProblem(type: string, size: number): string | null {
  if (!type.startsWith('image/')) return '영상 파일(PNG, JPG 등)만 올릴 수 있습니다';
  if (size > MAX_IMAGE_BYTES) return '3MB 이하의 영상만 올릴 수 있습니다';
  return null;
}

export function blockedReason(hasImage: boolean, question: string): string | null {
  if (!hasImage) return '영상을 먼저 올리세요';
  if (!question.trim()) return '질문을 입력하세요';
  return null;
}

export function hasKorean(text: string): boolean {
  return /[ᄀ-ᇿ㄰-㆏가-힯]/.test(text);
}

export const EXAMPLES = {
  vqarad: ['What type of imaging is this?', 'Is the heart enlarged?', 'Where is the abnormality located?'],
  slake: [
    'What modality is used to take this image?',
    'Which organs are shown in this image?',
    'Is there any abnormality in this image?',
  ],
};
