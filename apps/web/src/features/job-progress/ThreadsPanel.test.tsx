import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { ApiClient } from '../../api/ApiClient';
import { ApiProvider } from '../../api/ApiProvider';
import { createMockApiClient } from '../../mocks/MockApiClient';
import { ThreadsPanel } from './ThreadsPanel';

function show(overrides: Partial<ApiClient>) {
  render(
    <ApiProvider client={{ ...createMockApiClient(), ...overrides }}>
      <ThreadsPanel jobId="job_1" />
    </ApiProvider>,
  );
}

describe('hilos a cargar', () => {
  it('lista cada bloque con su hilo Janome y marca el que casi no tiene puntadas', async () => {
    show({
      getThreads: vi.fn(async () => ({
        schema_version: '0.1-threads', job_id: 'job_1', chart: 'Janome', tiny_below_stitches: 30,
        threads: [
          { block: 1, janome_number: '232', name: 'Navy Blue', hex: '#071650', stitches: 10, tiny: true },
          { block: 2, janome_number: '002', name: 'Black', hex: '#000000', stitches: 4980, tiny: false },
        ],
      })),
    });
    expect(await screen.findByText('Janome 232 · Navy Blue')).toBeInTheDocument();
    expect(screen.getByText('Janome 002 · Black')).toBeInTheDocument();
    expect(screen.getAllByText(/casi sin puntadas/)).toHaveLength(1);
  });

  it('si la lista no llega no muestra nada', async () => {
    const getThreads = vi.fn(async () => {
      throw new Error('409');
    });
    show({ getThreads });
    await vi.waitFor(() => expect(getThreads).toHaveBeenCalled());
    expect(screen.queryByText('Hilos a cargar')).not.toBeInTheDocument();
  });
});
