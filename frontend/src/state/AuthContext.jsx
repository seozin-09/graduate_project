import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, clearTokens, getTokens, refreshAccessToken, setTokens } from '../api/client.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(getTokens().access));

  const logout = useCallback(async () => {
    const { refresh } = getTokens();
    try {
      if (refresh) await api.post('/auth/logout/', { refresh });
    } catch {
      // Token cleanup still needs to happen even if the server already invalidated it.
    }
    clearTokens();
    setUser(null);
  }, []);

  const loadMe = useCallback(async () => {
    const { refresh } = getTokens();
    if (!refresh) {
      setChecking(false);
      return null;
    }
    try {
      // Restore a fresh access token before rendering a protected route after reload.
      await refreshAccessToken();
      const res = await api.get('/auth/me/');
      setUser(res.data);
      return res.data;
    } catch {
      clearTokens();
      setUser(null);
      return null;
    } finally {
      setChecking(false);
    }
  }, []);

  const login = useCallback(async (username, password) => {
    const res = await api.post('/auth/login/', { username, password });
    setTokens(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, []);

  useEffect(() => {
    loadMe();
    const onExpired = () => {
      clearTokens();
      setUser(null);
    };
    window.addEventListener('auth-expired', onExpired);
    return () => window.removeEventListener('auth-expired', onExpired);
  }, [loadMe]);

  const value = useMemo(() => ({ user, checking, login, logout, loadMe }), [user, checking, login, logout, loadMe]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
