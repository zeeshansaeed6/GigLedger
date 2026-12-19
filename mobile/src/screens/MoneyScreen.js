import { useState } from 'react';
import { ActivityIndicator, Alert, Text } from 'react-native';
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { deleteEarning, deleteExpense, listEarnings, listExpenses } from '../api/money';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Row } from '../components/Row';
import { Screen } from '../components/Screen';
import { colors } from '../theme';
import { inr } from '../utils/dates';

const confirmDelete = (t, onYes) =>
  Alert.alert(t('money.deleteTitle'), t('money.deleteBody'), [
    { text: t('common.back'), style: 'cancel' },
    { text: t('money.delete'), style: 'destructive', onPress: onYes },
  ]);

function Earnings() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const q = useInfiniteQuery({
    queryKey: ['earnings'],
    queryFn: ({ pageParam }) => listEarnings(pageParam),
    initialPageParam: undefined,
    getNextPageParam: (last) => last.nextCursor ?? undefined,
  });
  const del = useMutation({
    mutationFn: deleteEarning,
    onSuccess: () => qc.invalidateQueries({ predicate: (x) => ['earnings', 'summary'].includes(x.queryKey[0]) }),
  });
  const items = q.data?.pages.flatMap((p) => p.items) ?? [];
  return (
    <>
      {q.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
      <ErrorBanner error={q.error ?? del.error} />
      {q.isSuccess && !items.length ? <Text style={{ fontSize: 18, color: colors.muted }}>{t('money.noEarnings')}</Text> : null}
      {items.map((e) => (
        <Row
          key={e.id}
          title={t(`platforms.${e.platform}`, { defaultValue: e.platform })}
          amount={inr(e.amountInr)}
          detail={e.dateFrom === e.dateTo ? e.dateFrom : `${e.dateFrom} → ${e.dateTo}`}
          deleteLabel={t('money.delete')}
          busy={del.isPending}
          onDelete={() => confirmDelete(t, () => del.mutate(e.id))}
        />
      ))}
      {q.hasNextPage ? <Button variant="secondary" label={t('money.more')} onPress={() => q.fetchNextPage()} disabled={q.isFetchingNextPage} /> : null}
      {q.isError ? <Button variant="secondary" label={t('common.retry')} onPress={() => q.refetch()} /> : null}
    </>
  );
}

function Expenses({ navigation }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ['expenses'], queryFn: listExpenses });
  const del = useMutation({
    mutationFn: deleteExpense,
    onSuccess: () => qc.invalidateQueries({ predicate: (x) => ['expenses', 'summary'].includes(x.queryKey[0]) }),
  });
  const items = q.data?.items ?? [];
  return (
    <>
      <Button label={t('money.addExpense')} onPress={() => navigation.navigate('AddExpense')} />
      {q.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
      <ErrorBanner error={q.error ?? del.error} />
      {q.isSuccess && !items.length ? <Text style={{ fontSize: 18, color: colors.muted }}>{t('money.noExpenses')}</Text> : null}
      {items.map((e) => (
        <Row
          key={e.id}
          title={t(`categories.${e.category}`)}
          amount={inr(e.amountInr)}
          detail={e.note ? `${e.spentOn} · ${e.note}` : e.spentOn}
          deleteLabel={t('money.delete')}
          busy={del.isPending}
          onDelete={() => confirmDelete(t, () => del.mutate(e.id))}
        />
      ))}
      {q.isError ? <Button variant="secondary" label={t('common.retry')} onPress={() => q.refetch()} /> : null}
    </>
  );
}

export function MoneyScreen({ navigation }) {
  const { t } = useTranslation();
  const [tab, setTab] = useState('earnings');
  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>{t('money.title')}</Text>
      <Choice label="" options={['earnings', 'expenses']} value={tab} onChange={setTab} labelFor={(o) => t(`money.${o}`)} />
      {tab === 'earnings' ? <Earnings /> : <Expenses navigation={navigation} />}
    </Screen>
  );
}
