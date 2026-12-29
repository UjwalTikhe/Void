export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  expertise_level: string;
  preferred_language: string;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterCredentials {
  email: string;
  password: string;
  full_name: string;
}
