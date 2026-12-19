import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import { getLocales } from 'expo-localization';
import en from './en.json';
import hi from './hi.json';
import te from './te.json';

export const LANGUAGES = ['en', 'hi', 'te'];

const deviceLanguage = () => {
  const code = getLocales()[0]?.languageCode;
  return LANGUAGES.includes(code) ? code : 'en';
};

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, hi: { translation: hi }, te: { translation: te } },
  lng: deviceLanguage(),
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
});

export default i18n;
