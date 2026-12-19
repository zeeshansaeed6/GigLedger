import { useState } from 'react';
import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { requestOtp } from '../api/auth';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

// TODO(week 3): WhatsApp channel choice once the API supports it.
export function LoginScreen({ navigation }) {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const send = async () => {
    setBusy(true);
    setError(null);
    try {
      const destination = email.trim();
      const r = await requestOtp(destination);
      navigation.navigate('Otp', { destination, ...r });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.text }}>
        {t('login.title')}
      </Text>
      <Field
        label={t('login.label')}
        hint={t('login.hint')}
        placeholder={t('login.placeholder')}
        value={email}
        onChangeText={setEmail}
        keyboardType="email-address"
        autoCapitalize="none"
        autoComplete="email"
        autoCorrect={false}
      />
      <ErrorBanner error={error} />
      <Button label={busy ? t('common.loading') : t('login.send')} disabled={busy || !email.trim()} onPress={send} />
    </Screen>
  );
}
