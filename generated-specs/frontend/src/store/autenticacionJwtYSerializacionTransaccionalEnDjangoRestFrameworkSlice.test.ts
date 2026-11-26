import { describe, expect, it, vi } from 'vitest';
import { createAppStore } from './store';
import { executeCommand, loadAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItems } from './autenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkSlice';
import type { AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient } from '../api/autenticacion-jwt-y-serializacion-transaccional-en-django-rest-framework-client';

describe('autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework slice', () => {
  it('records the event returned by the backend', async () => {
    const result = { type: 'ProcessAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkCompleted', aggregateId: 'agg-1', version: 1 };
    const client = { execute: vi.fn().mockResolvedValue(result) } as unknown as AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient;
    const store = createAppStore({ autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework: client });

    await store.dispatch(executeCommand({ id: 'agg-1', command: 'process_autenticacion_jwt_y_serializacion_transaccional_en_django_rest_framework' }));

    expect(store.getState().autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework).toEqual({ events: [result], items: [], total: 0, status: 'idle', error: null });
  });

  it('loads the items the API reads', async () => {
    const client = { list: vi.fn().mockResolvedValue({ items: [{ id: 'agg-1', state: 'PENDING', version: 1 }], page: 1, size: 20, total: 1 }) } as unknown as AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient;
    const store = createAppStore({ autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework: client });

    await store.dispatch(loadAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItems());

    expect(store.getState().autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.items.map(i => i.id)).toEqual(['agg-1']);
    expect(store.getState().autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.total).toBe(1);
  });

  it('keeps the error message when the command fails', async () => {
    const client = { execute: vi.fn().mockRejectedValue(new Error('Command id is required')) } as unknown as AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient;
    const store = createAppStore({ autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework: client });

    await store.dispatch(executeCommand({ id: 'agg-1', command: 'process_autenticacion_jwt_y_serializacion_transaccional_en_django_rest_framework' }));

    expect(store.getState().autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.status).toBe('failed');
    expect(store.getState().autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.error).toBe('Command id is required');
  });
});
