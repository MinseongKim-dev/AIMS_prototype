'use client';

import { useRef, useState } from 'react';

interface Props {
  onImage: (base64: string, preview: string) => void;
}

export default function ImageUpload({ onImage }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  function handleFile(file: File) {
    if (!file.type.startsWith('image/')) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      const result = e.target?.result as string;
      setPreview(result);
      onImage(result.split(',')[1], result);
    };
    reader.readAsDataURL(file);
  }

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }

  return (
    <div
      className="case-upload"
      style={{
        border: `1.5px dashed ${dragging ? 'var(--accent-mid)' : preview ? 'var(--border)' : 'var(--border)'}`,
        borderRadius: 7,
        background: dragging ? 'var(--accent-xlight)' : preview ? '#000' : 'var(--surface)',
        minHeight: 190,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: 'pointer',
        flexShrink: 0,
        overflow: 'hidden',
        transition: 'border-color 0.15s, background 0.15s',
        position: 'relative',
      }}
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
    >
      {preview ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={preview}
            alt="업로드된 의료 영상"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
          <div
            style={{
              position: 'absolute',
              bottom: 0,
              left: 0,
              right: 0,
              background: 'rgba(0,0,0,0.5)',
              color: '#fff',
              fontSize: 11,
              textAlign: 'center',
              padding: '4px 0',
              opacity: 0,
              transition: 'opacity 0.15s',
            }}
            className="img-replace-hint"
          >
            클릭하여 교체
          </div>
        </>
      ) : (
        <div style={{ textAlign: 'center', padding: '0 16px' }}>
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
          <div style={{ fontSize: 12, fontWeight: 500, color: 'var(--muted)', marginBottom: 4 }}>
            영상 업로드
          </div>
          <div style={{ fontSize: 11, color: 'var(--muted-light)' }}>
            클릭 또는 드래그
          </div>
          <div style={{ fontSize: 10, color: 'var(--muted-light)', marginTop: 4 }}>
            X-ray · CT · MRI · 병리
          </div>
        </div>
      )}
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        style={{ display: 'none' }}
        onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
      />
    </div>
  );
}
