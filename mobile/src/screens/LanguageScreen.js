import { Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { Button } from '../components/Button';
import { Screen } from '../components/Screen';
import { LANGUAGES } from '../i18n';
import { saveLanguage } from '../storage/tokens';
import { colors } from '../theme';

export function LanguageScreen({ navigation }) {
  const { t, i18n } = useTranslation();
  const pick = async (lng) => {
    await i18n.changeLanguage(lng);
    await saveLanguage(lng);
    navigation.navigate('Welcome');
  };
  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.text }}>
        {t('language.title')}
      </Text>
      {LANGUAGES.map((lng) => (
        <Button key={lng} label={t(`language.${lng}`)} onPress={() => pick(lng)} />
      ))}
    </Screen>
  );
}
