import React, { createContext, useContext, useState, useEffect } from 'react';
import { User, LoginCredentials, RegisterCredentials } from '../types/auth.types';
import { authApi } from '../api/authApi';
import { setAccessToken, clearAccessToken, getAccessToken } from '../tokenStorage';
import { toast } from 'sonner';

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginCredentials) => Promise<void>;
  register: (credentials: RegisterCredentials) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const loadUser = async () => {
      // In a real app with HttpOnly cookies, we might call /auth/refresh here
      // For this implementation, if there's a token, we verify it by fetching user
      try {
        const token = getAccessToken();
        if (token) {
          const userData = await authApi.getMe();
          setUser(userData);
        } else {
          // Attempt silent refresh if using cookies (backend implemented)
          // const res = await api.post('/auth/refresh');
          // setAccessToken(res.data.access_token);
          // const userData = await authApi.getMe();
          // setUser(userData);
        }
      } catch (error) {
        clearAccessToken();
      } finally {
        setIsLoading(false);
      }
    };
    
    loadUser();
  }, []);

  const login = async (credentials: LoginCredentials) => {
    try {
      const { access_token } = await authApi.login(credentials);
      setAccessToken(access_token);
      const userData = await authApi.getMe();
      setUser(userData);
      toast.success('Logged in successfully');
    } catch (error) {
      throw error;
    }
  };

  const register = async (credentials: RegisterCredentials) => {
    try {
      await authApi.register(credentials);
      // Auto login after register
      await login({ email: credentials.email, password: credentials.password });
    } catch (error) {
      throw error;
    }
  };

  const logout = async () => {
    try {
      if (getAccessToken()) {
        await authApi.logout();
      }
    } catch (error) {
      console.error('Logout error', error);
    } finally {
      clearAccessToken();
      setUser(null);
      window.location.href = '/login';
    }
  };

  return (
    <AuthContext.Provider value={{ user, isAuthenticated: !!user, isLoading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuthContext() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuthContext must be used within an AuthProvider');
  }
  return context;
}
