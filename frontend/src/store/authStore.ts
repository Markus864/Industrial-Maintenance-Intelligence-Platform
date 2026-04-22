import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { AuthState } from '../types';

interface StoredUser {
  user_id: number;
  role: string;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: localStorage.getItem('imip_token'),
      user_id: (() => {
        try {
          const raw = localStorage.getItem('imip_user');
          if (!raw) return null;
          const parsed: StoredUser = JSON.parse(raw);
          return parsed.user_id ?? null;
        } catch {
          return null;
        }
      })(),
      role: (() => {
        try {
          const raw = localStorage.getItem('imip_user');
          if (!raw) return null;
          const parsed: StoredUser = JSON.parse(raw);
          return parsed.role ?? null;
        } catch {
          return null;
        }
      })(),

      login: (token: string, user_id: number, role: string) => {
        localStorage.setItem('imip_token', token);
        localStorage.setItem('imip_user', JSON.stringify({ user_id, role }));
        set({ token, user_id, role });
      },

      logout: () => {
        localStorage.removeItem('imip_token');
        localStorage.removeItem('imip_user');
        set({ token: null, user_id: null, role: null });
      },
    }),
    {
      name: 'imip-auth',
      // We manage our own localStorage keys, so skip zustand persist storage
      // and just use the in-memory state + manual localStorage writes above.
      // Use sessionStorage as the zustand persist backing store to avoid conflicts.
      storage: {
        getItem: () => null,
        setItem: () => {},
        removeItem: () => {},
      },
    }
  )
);
