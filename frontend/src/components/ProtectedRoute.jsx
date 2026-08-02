import { Navigate, useLocation } from 'react-router-dom';
import { getTokens } from '../api/client.js';
import { useAuth } from '../state/AuthContext.jsx';

export default function ProtectedRoute({ children }) {
  const { user, checking } = useAuth();
  const location = useLocation();
  const hasToken = Boolean(getTokens().access);

  if (checking) {
    return <main className="screen-message">관리자 인증을 확인하고 있습니다.</main>;
  }

  if (!user && !hasToken) {
    return <Navigate to="/admin/login" replace state={{ from: location }} />;
  }

  if (!user) {
    return <Navigate to="/admin/login" replace state={{ from: location, reason: 'expired' }} />;
  }

  return children;
}
