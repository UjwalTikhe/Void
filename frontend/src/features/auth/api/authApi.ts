import { api } from '@/lib/axios';
import { User, LoginCredentials, RegisterCredentials } from '../types/auth.types';

export const authApi = {
  login: async (credentials: LoginCredentials) => {
    const formData = new FormData();
    formData.append('username', credentials.email);
    formData.append('password', credentials.password);
    
    const response = await api.post<{ access_token: string; token_type: string }>('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    });
    return response.data;
  },
  
  register: async (credentials: RegisterCredentials) => {
    const response = await api.post<User>('/auth/register', credentials);
    return response.data;
  },
  
  logout: async () => {
    await api.post('/auth/logout');
  },
  
  getMe: async () => {
    const response = await api.get<User>('/auth/me');
    return response.data;
  }
};
