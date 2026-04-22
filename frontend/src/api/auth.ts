import axios from 'axios';
import type { LoginResponse } from '../types';

const STORAGE_TOKEN_KEY = 'imip_token';

export async function login(phone_number: string, password: string): Promise<LoginResponse> {
  // Use a plain axios call (not the intercepted client) to avoid redirect loops
  const response = await axios.post<LoginResponse>('/api/v1/auth/token', {
    phone_number,
    password,
  });

  const { access_token } = response.data;
  localStorage.setItem(STORAGE_TOKEN_KEY, access_token);

  return response.data;
}
