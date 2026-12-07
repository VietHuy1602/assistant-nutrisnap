/**
 * src/frontend/src/utils/googleSignIn.ts
 * Lấy ID token Google để gửi cho backend xác minh (POST /auth/google).
 * Dùng plugin @capgo/capacitor-social-login: web -> Google Identity Services, Android -> Credential Manager.
 * Cần VITE_GOOGLE_WEB_CLIENT_ID (Web client ID trong Google Cloud Console); để trống thì ẩn nút Google.
 */

const WEB_CLIENT_ID = (import.meta.env.VITE_GOOGLE_WEB_CLIENT_ID as string | undefined)?.trim() ?? '';

export const isGoogleSignInConfigured = (): boolean => WEB_CLIENT_ID.length > 0;

/** Người dùng tự đóng hộp chọn tài khoản: không coi là lỗi. */
export class GoogleSignInCancelled extends Error {}

// Bọc plugin trong object: plugin Capacitor là Proxy, trả thẳng từ hàm async sẽ treo (giống healthConnect.ts)
const plugin = async () => {
  const mod = await import('@capgo/capacitor-social-login');
  return { SocialLogin: mod.SocialLogin };
};

let initialized = false;

export async function getGoogleIdToken(): Promise<string> {
  if (!isGoogleSignInConfigured()) throw new Error('Đăng nhập Google chưa được cấu hình.');
  const { SocialLogin } = await plugin();
  if (!initialized) {
    // skipAuthOnlyAuthorizationAfterSignIn: chỉ cần idToken để đăng nhập, không xin thêm quyền Google API
    await SocialLogin.initialize({ google: { webClientId: WEB_CLIENT_ID, skipAuthOnlyAuthorizationAfterSignIn: true } });
    initialized = true;
  }
  try {
    const res = await SocialLogin.login({ provider: 'google', options: {} });
    const result = res.result as { idToken?: string | null };
    if (!result?.idToken) throw new Error('Google không trả về thông tin đăng nhập.');
    return result.idToken;
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    if (/cancel|canceled|cancelled|closed|dismiss|16:/i.test(msg)) throw new GoogleSignInCancelled(msg);
    throw err;
  }
}
