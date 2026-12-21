import { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { requestOtp, verifyOtp } from '../api/auth';
import { useAuth } from '../auth/AuthContext';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

export function OtpScreen({ route, navigation }) {
  const { t } = useTranslation();
  const { signIn } = useAuth();
  const { channel, destination } = route.params;
  const [challengeId, setChallengeId] = useState(route.params.challengeId);
  const [wait, setWait] = useState(route.params.resendAfterSec ?? 30);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (wait <= 0) return undefined;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);

  const verify = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await verifyOtp(challengeId, code);
      await signIn({ accessToken: r.accessToken, refreshToken: r.refreshToken });
    } catch (e) {
      setError(e);
      setBusy(false);
    }
  };

  const resend = async () => {
    setError(null);
    try {
      const r = await requestOtp(channel, destination);
      setChallengeId(r.challengeId);
      setWait(r.resendAfterSec ?? 30);
      setCode('');
    } catch (e) {
      setError(e);
    }
  };

  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.text }}>
        {t('otp.title')}
      </Text>
      <Text style={{ fontSize: 18, color: colors.muted }}>{t('otp.body', { destination })}</Text>
      <Field
        label={t('otp.label')}
        value={code}
        onChangeText={(v) => setCode(v.replace(/\D/g, '').slice(0, 6))}
        keyboardType="number-pad"
        autoComplete="one-time-code"
        maxLength={6}
      />
      <ErrorBanner error={error} />
      <Button label={busy ? t('common.loading') : t('otp.verify')} disabled={busy || code.length !== 6} onPress={verify} />
      <Button
        variant="secondary"
        label={wait > 0 ? t('otp.resendIn', { seconds: wait }) : t('otp.resend')}
        disabled={wait > 0}
        onPress={resend}
      />
      <Button variant="secondary" label={t(channel === 'whatsapp' ? 'otp.wrongNumber' : 'otp.wrongEmail')} onPress={() => navigation.goBack()} />
    </Screen>
  );
}
