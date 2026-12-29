const STORAGE_KEY = 'datamentor_access_token';

let accessToken: string | null = sessionStorage.getItem(STORAGE_KEY);

export const getAccessToken = () => accessToken;

export const setAccessToken = (token: string) => {
  accessToken = token;
  sessionStorage.setItem(STORAGE_KEY, token);
};

export const clearAccessToken = () => {
  accessToken = null;
  sessionStorage.removeItem(STORAGE_KEY);
};
