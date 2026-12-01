import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { es } from '../../copy/es';
import { Notice, NoticeTone } from '../../shared/components/Notice';
import {
  LOW_RESOLUTION_PX, cropToFile, hasColouredBackground, imagePixels, loadImage, rectBetween, type CropRect,
} from '../../shared/utils/imageCrop';

const PERCENT = 100;

interface CropStepProps {
  file: File;
  busy: boolean;
  onUpload: (file: File) => void;
  onCancel: () => void;
}

/**
 * Antes de subir: marcar solo el diseño (sin la prenda ni el fondo de un boceto) y, si se quiere, pasar a blanco la tela y
 * sus sombras. Sin recorte se sube la imagen tal cual.
 */
export function CropStep({ file, busy, onUpload, onCancel }: CropStepProps) {
  const text = es.crop;
  const [image, setImage] = useState<HTMLImageElement>();
  const [url, setUrl] = useState<string>();
  const [rect, setRect] = useState<CropRect>();
  const [whiten, setWhiten] = useState(true);
  const [coloured, setColoured] = useState(false);
  const [error, setError] = useState<string>();
  const start = useRef<{ x: number; y: number } | undefined>(undefined);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let current = true;
    // Sin vista previa (navegador sin URL de objetos) igual se puede subir la imagen tal cual.
    if (typeof URL.createObjectURL !== 'function') {
      setError(text.unreadable);
      return undefined;
    }
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    loadImage(file)
      .then((loaded) => {
        if (!current) return;
        setImage(loaded);
        const pixels = imagePixels(loaded);
        setColoured(pixels ? hasColouredBackground(pixels.data, pixels.width, pixels.height) : false);
      })
      .catch(() => current && setError(text.unreadable));
    return () => {
      current = false;
      URL.revokeObjectURL(objectUrl);
    };
  }, [file, text.unreadable]);

  const toImage = (event: PointerEvent<HTMLDivElement>) => {
    const bounds = box.current?.getBoundingClientRect();
    if (!bounds || !image) return { x: 0, y: 0 };
    return {
      x: ((event.clientX - bounds.left) / bounds.width) * image.naturalWidth,
      y: ((event.clientY - bounds.top) / bounds.height) * image.naturalHeight,
    };
  };
  const down = (event: PointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    start.current = toImage(event);
    setRect(undefined);
  };
  const move = (event: PointerEvent<HTMLDivElement>) => {
    if (!start.current || !image) return;
    setRect(rectBetween(start.current, toImage(event), image.naturalWidth, image.naturalHeight));
  };
  const up = () => {
    start.current = undefined;
  };

  const uploadCrop = async () => {
    if (!image) return;
    setError(undefined);
    try {
      const area = rect ?? { x: 0, y: 0, width: image.naturalWidth, height: image.naturalHeight };
      onUpload(await cropToFile(image, area, whiten, file.name));
    } catch (e) {
      setError(e instanceof Error ? e.message : text.unreadable);
    }
  };

  const size = rect ?? (image ? { width: image.naturalWidth, height: image.naturalHeight } : undefined);
  const lowResolution = size ? Math.max(size.width, size.height) < LOW_RESOLUTION_PX : false;
  return (
    <section className="crop" aria-label={text.title}>
      <h3>{text.title}</h3>
      <p className="field__hint">{text.intro}</p>
      {coloured && <Notice tone={NoticeTone.Warning}>{text.colouredBackground}</Notice>}
      {lowResolution && size && <Notice tone={NoticeTone.Warning}>{text.lowResolution(Math.max(size.width, size.height))}</Notice>}
      {url && (
        <div
          ref={box}
          className="crop__box"
          onPointerDown={down}
          onPointerMove={move}
          onPointerUp={up}
          role="presentation"
        >
          <img src={url} alt={text.alt(file.name)} draggable={false} />
          {rect && image && (
            <span
              className="crop__rect"
              style={{
                left: `${(rect.x / image.naturalWidth) * PERCENT}%`, top: `${(rect.y / image.naturalHeight) * PERCENT}%`,
                width: `${(rect.width / image.naturalWidth) * PERCENT}%`, height: `${(rect.height / image.naturalHeight) * PERCENT}%`,
              }}
            />
          )}
        </div>
      )}
      {size && <p className="field__hint">{rect ? text.selection(size.width, size.height) : text.noSelection}</p>}
      <label className="radio">
        <input type="checkbox" checked={whiten} onChange={(e) => setWhiten(e.target.checked)} /> {text.whiten}
      </label>
      {error && <Notice tone={NoticeTone.Error}>{error}</Notice>}
      <div className="row">
        <button type="button" onClick={uploadCrop} disabled={busy || !image}>
          {rect ? text.uploadCrop : text.uploadCleaned}
        </button>
        <button type="button" className="secondary" onClick={() => onUpload(file)} disabled={busy}>{text.uploadOriginal}</button>
        <button type="button" className="secondary" onClick={onCancel} disabled={busy}>{text.cancel}</button>
      </div>
    </section>
  );
}
