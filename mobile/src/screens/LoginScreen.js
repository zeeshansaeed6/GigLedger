import { useState } from 'react';
import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { requestOtp } from '../api/auth';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';
import { toIndianMobile } from '../utils/phone';

export function LoginScreen({ navigation }) {
  const { t } = useTranslation();
  // shortcut: email is preselected because WhatsApp stays off until Meta approves the template; switch then.
  const [channel, setChannel] = useState('email');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const byPhone = channel === 'whatsapp';
  const typed = (byPhone ? phone : email).trim();
  const pick = (c) => {
    setChannel(c);
    setError(null);
  };

  const send = async () => {
    setError(null);
    const destination = byPhone ? toIndianMobile(typed) : typed;
    if (!destination) return setError({ code: 'INVALID_PHONE' });
    setBusy(true);
    try {
      const r = await requestOtp(channel, destination);
      navigation.navigate('Otp', { channel, destination, ...r });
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
      <Choice label={t('login.how')} options={['email', 'whatsapp']} value={channel} onChange={pick} labelFor={(c) => t(`login.${c}`)} />
      {byPhone ? (
        <Field
          label={t('login.phoneLabel')}
          hint={t('login.phoneHint')}
          placeholder="98765 43210"
          value={phone}
          onChangeText={setPhone}
          keyboardType="phone-pad"
          autoComplete="tel"
          maxLength={18}
        />
      ) : (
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
      )}
      <ErrorBanner error={error} />
      <Button label={busy ? t('common.loading') : t('login.send')} disabled={busy || !typed} onPress={send} />
    </Screen>
  );
}
