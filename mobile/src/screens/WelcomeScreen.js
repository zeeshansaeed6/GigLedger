import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { Button } from '../components/Button';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

export function WelcomeScreen({ navigation }) {
  const { t } = useTranslation();
  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 30, fontWeight: '700', color: colors.primary }}>
        {t('welcome.title')}
      </Text>
      <Text style={{ fontSize: 19, lineHeight: 28, color: colors.text }}>{t('welcome.body')}</Text>
      <Button label={t('welcome.start')} onPress={() => navigation.navigate('Login')} />
    </Screen>
  );
}
