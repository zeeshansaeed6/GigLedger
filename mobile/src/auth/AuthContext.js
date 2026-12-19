import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { clearTokens, getTokens, setTokens } from '../storage/tokens';
import { api, setSignedOutHandler } from '../api/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [status, setStatus] = useState('loading'); // loading | signedOut | signedIn

  const signOut = useCallback(async () => {
    const tokens = await getTokens();
    // Best effort: revoke the session on the server, but always sign out locally.
    if (tokens?.refreshToken) {
      await api('/auth/logout', { method: 'POST', body: { refreshToken: tokens.refreshToken } }).catch(() => {});
    }
    await clearTokens();
    setStatus('signedOut');
  }, []);

  useEffect(() => {
    setSignedOutHandler(() => setStatus('signedOut'));
    getTokens().then((t) => setStatus(t?.refreshToken ? 'signedIn' : 'signedOut'));
  }, []);

  const signIn = useCallback(async (tokens) => {
    await setTokens(tokens);
    setStatus('signedIn');
  }, []);

  const value = useMemo(() => ({ status, signIn, signOut }), [status, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
