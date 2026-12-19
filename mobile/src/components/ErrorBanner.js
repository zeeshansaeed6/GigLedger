import { StyleSheet, Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { colors } from '../theme';

// Turns an API error code into a plain-language message in the worker's language.
export function ErrorBanner({ error }) {
  const { t } = useTranslation();
  if (!error) return null;
  const key = `errors.${error.code}`;
  return (
    <Text accessibilityRole="alert" style={styles.text}>
      {t(key, { defaultValue: t('errors.UNKNOWN_ERROR') })}
    </Text>
  );
}

const styles = StyleSheet.create({ text: { color: colors.danger, fontSize: 17, fontWeight: '600' } });
