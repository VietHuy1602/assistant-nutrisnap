/**
 * src/frontend/src/api/authApi.ts
 * Auth API module calling endpoints with apiClient (HttpOnly Cookie, Zero-Trust).
 */

import { apiClient } from './client';
import { AuthResponse, BaseResponse, LoginRequest, RegisterRequest } from '../types/api';
import { parseResponse } from './parseResponse';
import { authResponseSchema, baseResponseSchema } from './contracts';

/** Tài khoản đăng nhập liên kết và lịch sử đăng nhập gần đây (GET /auth/security) */
export interface AccountSecurity {
  email: string;
  has_password: boolean;
  identities: Array<{ provider: string; email: string | null; created_at: string; last_login_at: string | null }>;
  events: Array<{ method: string; success: boolean; reason: string | null; ip: string | null; device: string | null; created_at: string }>;
}

export const authApi = {
  async register(data: RegisterRequest): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/register', data);
    return parseResponse(authResponseSchema, res.data, 'POST /auth/register');
  },

  async login(data: LoginRequest): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/login', data);
    return parseResponse(authResponseSchema, res.data, 'POST /auth/login');
  },

  /** Gửi ID token Google cho backend xác minh; backend đặt cookie phiên giống đăng nhập mật khẩu. */
  async googleLogin(idToken: string): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/google', { id_token: idToken });
    return parseResponse(authResponseSchema, res.data, 'POST /auth/google');
  },

  async googleEnabled(): Promise<boolean> {
    const res = await apiClient.get<{ enabled: boolean }>('/auth/google/config');
    return Boolean(res.data?.enabled);
  },

  async security(signal?: AbortSignal): Promise<AccountSecurity> {
    const res = await apiClient.get<AccountSecurity>('/auth/security', { signal });
    return { ...res.data, identities: res.data?.identities ?? [], events: res.data?.events ?? [] };
  },

  async me(): Promise<AuthResponse> {
    const res = await apiClient.get<AuthResponse>('/auth/me');
    return parseResponse(authResponseSchema, res.data, 'GET /auth/me');
  },

  async logout(): Promise<BaseResponse> {
    const res = await apiClient.post<BaseResponse>('/auth/logout');
    return parseResponse(baseResponseSchema, res.data, 'POST /auth/logout');
  },
};
