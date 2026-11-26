import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { CommandName, CommandResult, createAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient, AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItem, Page } from '../api/autenticacion-jwt-y-serializacion-transaccional-en-django-rest-framework-client';

export interface AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkState {
  events: CommandResult[];
  items: AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItem[];
  total: number;
  status: 'idle' | 'loading' | 'failed';
  error: string | null;
}

const initialState: AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkState = { events: [], items: [], total: 0, status: 'idle', error: null };

/** Reads the tenant's Autenticación JWT y Serialización Transaccional en Django REST Framework aggregates (the List query). */
export const loadAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItems = createAsyncThunk<Page<AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItem>, Record<string, string> | undefined, { extra: { clients: { autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework: AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient } } }>(
  'autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework/load',
  (filters, { extra }) => extra.clients.autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.list(filters ?? {})
);

export interface ExecuteArgs {
  id: string;
  command: CommandName;
  payload?: Record<string, unknown>;
}

export const executeCommand = createAsyncThunk<CommandResult, ExecuteArgs, { extra: { clients: { autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework: AutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient } } }>(
  'autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework/execute',
  ({ id, command, payload }, { extra }) => extra.clients.autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework.execute(id, command, payload, { idempotencyKey: crypto.randomUUID() })
);

const autenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkSlice = createSlice({
  name: 'autenticacionJwtYSerializacionTransaccionalEnDjangoRestFramework',
  initialState,
  reducers: {},
  extraReducers: builder => {
    builder
      .addCase(executeCommand.pending, state => {
        state.status = 'loading';
        state.error = null;
      })
      .addCase(executeCommand.fulfilled, (state, action) => {
        state.status = 'idle';
        state.events.push(action.payload);
      })
      .addCase(executeCommand.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.error.message ?? 'Request failed';
      })
      .addCase(loadAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItems.fulfilled, (state, action) => {
        state.items = action.payload.items;
        state.total = action.payload.total;
      })
      .addCase(loadAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkItems.rejected, (state, action) => {
        state.error = action.error.message ?? 'Request failed';
      });
  }
});

export const autenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkReducer = autenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkSlice.reducer;
export const defaultClient = () => createAutenticacionJwtYSerializacionTransaccionalEnDjangoRestFrameworkClient({ baseUrl: import.meta.env.VITE_API_URL ?? '' });
