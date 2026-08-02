import { X } from 'lucide-react';
import { useEffect } from 'react';

export default function DescriptionModal({ title, description, onClose }) {
  useEffect(() => {
    const onKeyDown = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal-panel description-panel" onMouseDown={(event) => event.stopPropagation()}>
        <button className="icon-button modal-close" type="button" onClick={onClose} aria-label="닫기">
          <X size={18} />
        </button>
        <h2>{title}</h2>
        <p className="full-description">{description}</p>
      </section>
    </div>
  );
}
