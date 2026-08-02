import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

let refreshPromise = null;

export function getTokens() {
  return {
    access: localStorage.getItem('accessToken'),
    refresh: localStorage.getItem('refreshToken'),
  };
}

export function setTokens(tokens) {
  if (tokens.access) localStorage.setItem('accessToken', tokens.access);
  if (tokens.refresh) localStorage.setItem('refreshToken', tokens.refresh);
}

export function clearTokens() {
  localStorage.removeItem('accessToken');
  localStorage.removeItem('refreshToken');
}

export function refreshAccessToken() {
  const { refresh } = getTokens();
  if (!refresh) return Promise.reject(new Error('No refresh token available.'));

  refreshPromise =
    refreshPromise ||
    api
      .post('/auth/refresh/', { refresh })
      .then((res) => {
        setTokens(res.data);
        return res.data.access;
      })
      .finally(() => {
        refreshPromise = null;
      });

  return refreshPromise;
}

api.interceptors.request.use((config) => {
  const { access } = getTokens();
  if (access) {
    config.headers.Authorization = `Bearer ${access}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const status = error.response?.status;
    const isAuthEndpoint = original?.url?.includes('/auth/login/') || original?.url?.includes('/auth/refresh/');

    if (status === 401 && original && !original._retry && !isAuthEndpoint) {
      original._retry = true;
      if (!getTokens().refresh) {
        clearTokens();
        window.dispatchEvent(new Event('auth-expired'));
        return Promise.reject(error);
      }

      try {
        const access = await refreshAccessToken();
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch (refreshError) {
        clearTokens();
        window.dispatchEvent(new Event('auth-expired'));
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  },
);

export function errorMessage(error, fallback = '요청을 처리하지 못했습니다.') {
  const data = error?.response?.data;
  if (!data) return error?.message || fallback;
  const errors = data.errors || data;
  if (typeof errors === 'string') {
    if (/<(?:!doctype|html|head|body)\b/i.test(errors)) return fallback;
    return errors;
  }
  if (Array.isArray(errors)) return errors.join(' ');
  if (typeof errors === 'object') {
    const message = Object.entries(errors)
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(' ') : value}`)
      .join('\n');
    return /<(?:!doctype|html|head|body)\b/i.test(message) ? fallback : message;
  }
  return fallback;
}
