import { useState } from 'react';
import { ActivityIndicator, Text } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { useTranslation } from 'react-i18next';
import { uploadScreenshot } from '../api/captures';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/ErrorBanner';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

export function CaptureScreen({ navigation }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function pick() {
    setError(null);
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.8 });
    if (r.canceled) return;
    const asset = r.assets[0];
    setBusy(true);
    try {
      const c = await uploadScreenshot({ uri: asset.uri, mimeType: asset.mimeType });
      // draft is null when the AI service was slow or down: the form opens empty for manual entry.
      navigation.replace('Confirm', { captureId: c.captureId, draft: c.draft, aiFailed: !c.draft });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>
        {t('capture.title')}
      </Text>
      <Text style={{ fontSize: 19, color: colors.text }}>{t('capture.body')}</Text>
      <ErrorBanner error={error} />
      {busy ? (
        <>
          <ActivityIndicator size="large" color={colors.primary} />
          <Text style={{ fontSize: 18, color: colors.muted }}>{t('capture.reading')}</Text>
        </>
      ) : (
        <>
          <Button label={t('capture.pick')} onPress={pick} />
          <Button variant="secondary" label={t('capture.manual')} onPress={() => navigation.replace('Confirm', { captureId: null, draft: null })} />
        </>
      )}
    </Screen>
  );
}
