import { X } from 'lucide-react';
import { useEffect } from 'react';

export default function ConfirmModal({ title, message, confirmText = '삭제', onConfirm, onCancel, busy }) {
  useEffect(() => {
    const onKeyDown = (event) => {
      if (event.key === 'Escape') onCancel();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onCancel]);

  return (
    <div className="modal-backdrop" onMouseDown={onCancel}>
      <section className="modal-panel confirm-panel" onMouseDown={(event) => event.stopPropagation()}>
        <button className="icon-button modal-close" type="button" onClick={onCancel} aria-label="닫기">
          <X size={18} />
        </button>
        <h2>{title}</h2>
        <p>{message}</p>
        <div className="modal-actions">
          <button type="button" className="ghost-button" onClick={onCancel} disabled={busy}>
            취소
          </button>
          <button type="button" className="danger-button" onClick={onConfirm} disabled={busy}>
            {busy ? '처리 중...' : confirmText}
          </button>
        </div>
      </section>
    </div>
  );
}
