'use client';

import { CSSProperties, useEffect, useRef, useState } from 'react';
import { fileProblem } from '../lib/input';
import { createLatest } from '../lib/latest';

interface Props {
  onImage: (base64: string | null) => void;
  disabled: boolean;
}

const SMALL_BUTTON: CSSProperties = {
  flex: 1,
  padding: '4px 0',
  borderRadius: 5,
  border: '1px solid var(--border)',
  background: 'var(--bg-card)',
  color: 'var(--muted)',
  fontFamily: 'inherit',
  fontSize: 12,
  cursor: 'pointer',
};

export default function ImageUpload({ onImage, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [zoomed, setZoomed] = useState(false);
  const [nextRead] = useState(createLatest);

  useEffect(() => {
    if (!zoomed) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setZoomed(false); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [zoomed]);

  // A refused file leaves the current image in place.
  function handleFile(file: File) {
    if (disabled) return;
    const refused = fileProblem(file.type, file.size);
    setProblem(refused);
    if (refused) return;
    const isLatest = nextRead();
    onImage(null);                  // nothing can be sent while the new image is still being read
    const reader = new FileReader();
    reader.onload = (e) => {
      if (!isLatest()) return;      // replaced or deleted meanwhile
      const result = e.target?.result as string;
      setPreview(result);
      onImage(result.split(',')[1]);
    };
    reader.onerror = () => {
      if (!isLatest()) return;
      setPreview(null);
      setProblem('영상을 읽지 못했습니다');
    };
    reader.readAsDataURL(file);
  }

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }

  function choose() {
    if (!disabled) inputRef.current?.click();
  }

  function remove() {
    nextRead();
    setZoomed(false);
    setPreview(null);
    setProblem(null);
    onImage(null);
  }

  return (
    <div className="case-upload" style={{ flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 6 }}>
      <button
        type="button"
        onClick={preview ? () => setZoomed(true) : choose}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        aria-label={preview ? '영상 크게 보기' : '영상 업로드'}
        style={{
          border: `1.5px dashed ${dragging ? 'var(--accent-mid)' : 'var(--border)'}`,
          borderRadius: 7,
          background: dragging ? 'var(--accent-xlight)' : preview ? '#000' : 'var(--surface)',
          height: 190,
          padding: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          cursor: preview ? 'zoom-in' : disabled ? 'default' : 'pointer',
          overflow: 'hidden',
          fontFamily: 'inherit',
          transition: 'border-color 0.15s, background 0.15s',
        }}
      >
        {preview ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={preview}
            alt="업로드된 의료 영상"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
        ) : (
          <span style={{ display: 'block', textAlign: 'center', padding: '0 16px' }}>
            {/* X-ray / scan icon */}
            <svg
              width="40"
              height="40"
              viewBox="0 0 40 40"
              fill="none"
              style={{ margin: '0 auto 10px', display: 'block', opacity: 0.4 }}
              aria-hidden
            >
              <rect x="5" y="5" width="30" height="30" rx="3" stroke="#0369a1" strokeWidth="1.5" />
              <line x1="5" y1="12" x2="35" y2="12" stroke="#0369a1" strokeWidth="1" strokeOpacity="0.5" />
              <circle cx="20" cy="23" r="6" stroke="#0369a1" strokeWidth="1.5" />
              <line x1="20" y1="17" x2="20" y2="29" stroke="#0369a1" strokeWidth="1" strokeOpacity="0.5" />
              <line x1="14" y1="23" x2="26" y2="23" stroke="#0369a1" strokeWidth="1" strokeOpacity="0.5" />
            </svg>
            <span style={{ display: 'block', fontSize: 12, fontWeight: 500, color: 'var(--muted)', marginBottom: 4 }}>
              영상 업로드
            </span>
            <span style={{ display: 'block', fontSize: 11, color: 'var(--muted-light)' }}>클릭 또는 드래그</span>
            <span style={{ display: 'block', fontSize: 10, color: 'var(--muted-light)', marginTop: 4 }}>
              PNG · JPG, 3MB 이하
            </span>
          </span>
        )}
      </button>

      {preview && (
        <div style={{ display: 'flex', gap: 6 }}>
          <button type="button" onClick={choose} disabled={disabled} style={SMALL_BUTTON}>교체</button>
          <button type="button" onClick={remove} disabled={disabled} style={SMALL_BUTTON}>삭제</button>
        </div>
      )}

      {problem && (
        <div role="alert" style={{ fontSize: 12, color: '#b91c1c' }}>{problem}</div>
      )}

      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        style={{ display: 'none' }}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = '';          // so that the same file can be chosen again
          if (file) handleFile(file);
        }}
      />

      {zoomed && preview && (
        <div
          role="dialog"
          aria-label="영상 크게 보기"
          onClick={() => setZoomed(false)}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 50,
            background: 'rgba(0, 0, 0, 0.88)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
            cursor: 'zoom-out',
          }}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={preview}
            alt="업로드된 의료 영상 (크게)"
            onClick={(e) => e.stopPropagation()}
            style={{ maxWidth: '100%', maxHeight: '100%', width: 'auto', height: '100%', objectFit: 'contain', cursor: 'default' }}
          />
          <span style={{ position: 'absolute', top: 12, right: 16, color: '#fff', fontSize: 13 }}>닫기 (Esc)</span>
        </div>
      )}
    </div>
  );
}
