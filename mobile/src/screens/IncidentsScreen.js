import { ActivityIndicator, Text } from 'react-native';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { listIncidents } from '../api/incidents';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/ErrorBanner';
import { Row } from '../components/Row';
import { Screen } from '../components/Screen';
import { colors } from '../theme';

export function IncidentsScreen({ navigation }) {
  const { t } = useTranslation();
  const q = useQuery({ queryKey: ['incidents'], queryFn: listIncidents });
  const items = q.data?.items ?? [];
  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>{t('incidents.title')}</Text>
      <Text style={{ fontSize: 18, color: colors.text }}>{t('incidents.body')}</Text>
      <Button label={t('incidents.report')} onPress={() => navigation.navigate('IncidentWizard')} />
      {q.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
      <ErrorBanner error={q.error} />
      {q.isSuccess && !items.length ? <Text style={{ fontSize: 18, color: colors.muted }}>{t('incidents.none')}</Text> : null}
      {items.map((i) => (
        <Row
          key={i.id}
          title={t(`platforms.${i.platform}`, { defaultValue: i.platform })}
          amount={t(`incidents.status.${i.status}`)}
          detail={`${t(`incidents.type.${i.type}`)} · ${i.occurredOn}`}
          deleteLabel={t('incidents.open')}
          onDelete={() => navigation.navigate('IncidentWizard', { incident: i })}
        />
      ))}
      {q.isError ? <Button variant="secondary" label={t('common.retry')} onPress={() => q.refetch()} /> : null}
    </Screen>
  );
}
