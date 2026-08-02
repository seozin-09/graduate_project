import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';
import App from './App.jsx';
import { AuthProvider } from './state/AuthContext.jsx';

describe('admin route protection', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('redirects unauthenticated admin users to login', async () => {
    render(
      <MemoryRouter initialEntries={['/admin']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: '"졸업작품 전시관" 관리자 로그인' })).toBeInTheDocument();
    });
  });
});
