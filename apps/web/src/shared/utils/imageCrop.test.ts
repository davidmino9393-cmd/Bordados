import { describe, expect, it } from 'vitest';
import { hasColouredBackground, rectBetween, whitenNeutral } from './imageCrop';

function image(width: number, height: number, border: number[], centre: number[]) {
  const data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const edge = x < 4 || y < 4 || x >= width - 4 || y >= height - 4;
      data.set(edge ? border : centre, (y * width + x) * 4);
    }
  }
  return data;
}

describe('recorte antes de subir', () => {
  it('el rectángulo sale de dos puntos en cualquier orden y queda dentro de la imagen', () => {
    expect(rectBetween({ x: 80, y: 60 }, { x: 20, y: 10 }, 100, 50)).toEqual({ x: 20, y: 10, width: 60, height: 40 });
    expect(rectBetween({ x: -5, y: -5 }, { x: 500, y: 500 }, 100, 50)).toEqual({ x: 0, y: 0, width: 100, height: 50 });
  });

  it('un fondo gris de boceto se avisa; blanco o transparente no', () => {
    expect(hasColouredBackground(image(20, 20, [200, 200, 205, 255], [255, 0, 0, 255]), 20, 20)).toBe(true);
    expect(hasColouredBackground(image(20, 20, [255, 255, 255, 255], [255, 0, 0, 255]), 20, 20)).toBe(false);
    expect(hasColouredBackground(image(20, 20, [0, 0, 0, 0], [255, 0, 0, 255]), 20, 20)).toBe(false);
  });

  it('la limpieza pasa a blanco la tela y sus sombras, nunca un color ni el negro del contorno', () => {
    const data = new Uint8ClampedArray([210, 210, 214, 255, 245, 223, 0, 255, 0, 0, 0, 255, 180, 182, 185, 255]);
    expect(whitenNeutral(data)).toBe(2);
    expect(Array.from(data)).toEqual([255, 255, 255, 255, 245, 223, 0, 255, 0, 0, 0, 255, 255, 255, 255, 255]);
  });
});
