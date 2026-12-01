// Recorte y limpieza de la imagen ANTES de subirla (en el navegador). La autoridad sigue siendo el servidor: esto solo evita
// mandar un boceto entero (la prenda, el fondo gris, otra vista) cuando se quiere bordar un diseño.

export interface CropRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Un diseño con menos píxeles que esto en su lado mayor sale tosco: cada píxel pasa a valer varias décimas de mm. */
export const LOW_RESOLUTION_PX = 600;
/** Borde de la imagen: si en promedio no es blanco ni transparente, parece un boceto o la foto de una prenda. */
const BORDER_WHITE_MIN = 235;
const BORDER_SAMPLE_PX = 4;
/** Píxel «tela o sombra»: casi sin color y claro. Se pasa a blanco si se pide. */
const NEUTRAL_MAX_SPREAD = 28;
const NEUTRAL_MIN_CHANNEL = 170;
const OPAQUE = 255;
const CHANNELS = 4;

/** Rectángulo entre dos puntos arrastrados, siempre dentro de la imagen y con lado mínimo de 1 px. */
export function rectBetween(a: { x: number; y: number }, b: { x: number; y: number }, width: number, height: number): CropRect {
  const clamp = (v: number, max: number) => Math.min(Math.max(Math.round(v), 0), max);
  const x0 = clamp(Math.min(a.x, b.x), width - 1);
  const y0 = clamp(Math.min(a.y, b.y), height - 1);
  const x1 = clamp(Math.max(a.x, b.x), width);
  const y1 = clamp(Math.max(a.y, b.y), height);
  return { x: x0, y: y0, width: Math.max(1, x1 - x0), height: Math.max(1, y1 - y0) };
}

/** true si el borde de la imagen no es blanco ni transparente (fondo gris, tela, foto). */
export function hasColouredBackground(data: Uint8ClampedArray, width: number, height: number): boolean {
  let sum = 0;
  let count = 0;
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const edge = x < BORDER_SAMPLE_PX || y < BORDER_SAMPLE_PX || x >= width - BORDER_SAMPLE_PX || y >= height - BORDER_SAMPLE_PX;
      if (!edge) continue;
      const i = (y * width + x) * CHANNELS;
      const alpha = data[i + 3] / OPAQUE;
      // Transparente cuenta como blanco: es fondo.
      sum += alpha * Math.min(data[i], data[i + 1], data[i + 2]) + (1 - alpha) * OPAQUE;
      count += 1;
    }
  }
  return count > 0 && sum / count < BORDER_WHITE_MIN;
}

/** Pasa a blanco los píxeles casi sin color y claros (la tela, sus pliegues y sombras). Modifica `data`. */
export function whitenNeutral(data: Uint8ClampedArray): number {
  let changed = 0;
  for (let i = 0; i < data.length; i += CHANNELS) {
    const r = data[i];
    const g = data[i + 1];
    const b = data[i + 2];
    if (Math.max(r, g, b) - Math.min(r, g, b) < NEUTRAL_MAX_SPREAD && Math.min(r, g, b) > NEUTRAL_MIN_CHANNEL) {
      data[i] = OPAQUE;
      data[i + 1] = OPAQUE;
      data[i + 2] = OPAQUE;
      changed += 1;
    }
  }
  return changed;
}

export function loadImage(file: Blob): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('No se pudo leer la imagen.'));
    image.src = url;
  });
}

/** PNG con el recorte (y la limpieza opcional), con el nombre original. */
export async function cropToFile(image: HTMLImageElement, rect: CropRect, whiten: boolean, name: string): Promise<File> {
  const canvas = document.createElement('canvas');
  canvas.width = rect.width;
  canvas.height = rect.height;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('El navegador no permite recortar imágenes.');
  context.fillStyle = '#ffffff';
  context.fillRect(0, 0, rect.width, rect.height);
  context.drawImage(image, rect.x, rect.y, rect.width, rect.height, 0, 0, rect.width, rect.height);
  if (whiten) {
    const pixels = context.getImageData(0, 0, rect.width, rect.height);
    whitenNeutral(pixels.data);
    context.putImageData(pixels, 0, 0);
  }
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('No se pudo generar el recorte.');
  const base = name.replace(/\.[^.]+$/, '');
  return new File([blob], `${base}-recorte.png`, { type: 'image/png' });
}

/** Píxeles del borde de la imagen, para el aviso de fondo. null si el navegador no deja leerlos. */
export function imagePixels(image: HTMLImageElement): ImageData | null {
  const canvas = document.createElement('canvas');
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const context = canvas.getContext('2d');
  if (!context) return null;
  context.drawImage(image, 0, 0);
  try {
    return context.getImageData(0, 0, canvas.width, canvas.height);
  } catch {
    return null;
  }
}
