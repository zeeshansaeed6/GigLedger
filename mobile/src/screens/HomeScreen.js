import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { getSummary } from '../api/summary';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/ErrorBanner';
import { Screen } from '../components/Screen';
import { colors, space } from '../theme';
import { inr, todayAndWeek } from '../utils/dates';

function Card({ title, range }) {
  const { t } = useTranslation();
  const q = useQuery({ queryKey: ['summary', range.from, range.to], queryFn: () => getSummary(range) });
  const s = q.data;
  return (
    <View style={styles.card}>
      <Text style={styles.cardTitle}>{title}</Text>
      {q.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
      <ErrorBanner error={q.error} />
      {s ? (
        <>
          <Text style={styles.big}>{inr(s.netInr)}</Text>
          <Text style={styles.muted}>{t('home.net')}</Text>
          <Text style={styles.line}>{t('home.earned', { amount: inr(s.earningsInr) })}</Text>
          <Text style={styles.line}>{t('home.spent', { amount: inr(s.expensesInr) })}</Text>
          {s.trueHourlyInr == null ? null : (
            <Text style={styles.line}>{t('home.hourly', { amount: inr(s.trueHourlyInr) })}</Text>
          )}
          {s.coveragePct == null ? null : (
            <Text style={styles.muted}>{t('home.coverage', { pct: s.coveragePct })}</Text>
          )}
        </>
      ) : null}
      {q.isError ? <Button variant="secondary" label={t('common.retry')} onPress={() => q.refetch()} /> : null}
    </View>
  );
}

export function HomeScreen({ navigation }) {
  const { t } = useTranslation();
  const { today, week } = todayAndWeek();
  return (
    <Screen>
      <Text accessibilityRole="header" style={styles.title}>{t('home.title')}</Text>
      <Button label={t('home.add')} onPress={() => navigation.navigate('Capture')} />
      <Button variant="secondary" label={t('home.money')} onPress={() => navigation.navigate('Money')} />
      <Card title={t('home.today')} range={today} />
      <Card title={t('home.week')} range={week} />
      <Button variant="secondary" label={t('home.incidents')} onPress={() => navigation.navigate('Incidents')} />
      <Button variant="secondary" label={t('home.settings')} onPress={() => navigation.navigate('Settings')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  title: { fontSize: 28, fontWeight: '700', color: colors.primary },
  card: { backgroundColor: colors.surface, borderRadius: 12, padding: space.m, gap: space.s },
  cardTitle: { fontSize: 20, fontWeight: '700', color: colors.text },
  big: { fontSize: 36, fontWeight: '700', color: colors.primary },
  line: { fontSize: 18, color: colors.text },
  muted: { fontSize: 16, color: colors.muted },
});
