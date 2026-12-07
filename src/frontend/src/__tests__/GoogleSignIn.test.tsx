import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

const google = vi.hoisted(() => ({ configured: true, token: vi.fn() }));
vi.mock('../utils/googleSignIn', () => ({
  isGoogleSignInConfigured: () => google.configured,
  getGoogleIdToken: google.token,
  GoogleSignInCancelled: class extends Error {},
}));
const auth = vi.hoisted(() => ({ loginWithGoogle: vi.fn() }));
vi.mock('../context/AuthContext', () => ({ useAuth: () => auth }));

import { GoogleSignInButton } from '../components/GoogleSignInButton';
import { AccountSecurityPage } from '../pages/AccountSecurityPage';
import { authApi } from '../api/authApi';

describe('Đăng nhập Google & Bảo mật tài khoản', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    google.configured = true;
  });

  it('hides the button until both the app and the server have Google configured', async () => {
    google.configured = false;
    const cfg = vi.spyOn(authApi, 'googleEnabled').mockResolvedValue(true);
    const { container } = render(<GoogleSignInButton onSuccess={vi.fn()} />);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
    expect(cfg).not.toHaveBeenCalled();
  });

  it('sends the Google ID token to the backend and reports whether a goal exists', async () => {
    vi.spyOn(authApi, 'googleEnabled').mockResolvedValue(true);
    google.token.mockResolvedValue('id-token-from-google');
    auth.loginWithGoogle.mockResolvedValue(false);
    const onSuccess = vi.fn();
    const user = userEvent.setup();
    render(<GoogleSignInButton onSuccess={onSuccess} />);
    await user.click(await screen.findByRole('button', { name: 'Tiếp tục với Google' }));
    expect(auth.loginWithGoogle).toHaveBeenCalledWith('id-token-from-google');
    expect(onSuccess).toHaveBeenCalledWith(false);
  });

  it('shows linked Google account and the login history with failures', async () => {
    vi.spyOn(authApi, 'security').mockResolvedValue({
      email: 'lan@example.com', has_password: true,
      identities: [{ provider: 'google', email: 'lan@example.com', created_at: '2026-12-01T01:00:00Z', last_login_at: '2026-12-07T01:00:00Z' }],
      events: [
        { method: 'google', success: true, reason: null, ip: '10.0.2.16', device: 'Android (ứng dụng)', created_at: '2026-12-07T01:00:00Z' },
        { method: 'password', success: false, reason: 'sai_thong_tin', ip: '1.2.3.4', device: 'Chrome trên Windows', created_at: '2026-12-06T01:00:00Z' },
      ],
    });
    render(<MemoryRouter><AccountSecurityPage /></MemoryRouter>);
    expect(await screen.findByText(/Đã liên kết lan@example.com/)).toBeInTheDocument();
    expect(screen.getByText('1 lần thất bại gần đây – nếu không phải bạn, hãy đổi mật khẩu.')).toBeInTheDocument();
    expect(screen.getByText(/Sai mật khẩu/)).toBeInTheDocument();
    expect(screen.getByText('Android (ứng dụng) · 10.0.2.16')).toBeInTheDocument();
  });
});
