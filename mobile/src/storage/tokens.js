import * as SecureStore from 'expo-secure-store';

const KEY = 'gigledger.tokens';
const LANG = 'gigledger.language';

export const getTokens = async () => {
  const raw = await SecureStore.getItemAsync(KEY);
  return raw ? JSON.parse(raw) : null;
};
export const setTokens = ({ accessToken, refreshToken }) =>
  SecureStore.setItemAsync(KEY, JSON.stringify({ accessToken, refreshToken }));
export const clearTokens = () => SecureStore.deleteItemAsync(KEY);

export const getSavedLanguage = () => SecureStore.getItemAsync(LANG);
export const saveLanguage = (lng) => SecureStore.setItemAsync(LANG, lng);
