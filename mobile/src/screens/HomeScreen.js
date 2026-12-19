import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../auth/AuthContext';
import { Button } from '../components/Button';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

// TODO(week 4): today and week totals, true hourly rate, quick add.
export function HomeScreen() {
  const { t } = useTranslation();
  const { signOut } = useAuth();
  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>
        {t('home.title')}
      </Text>
      <Text style={{ fontSize: 19, color: colors.text }}>{t('home.body')}</Text>
      <Button variant="secondary" label={t('home.logout')} onPress={signOut} />
    </Screen>
  );
}
