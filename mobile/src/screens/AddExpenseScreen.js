import { useState } from 'react';
import { Text } from 'react-native';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { createExpense } from '../api/money';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';
import { CATEGORIES, emptyExpense, expenseToBody } from '../utils/expenseForm';

export function AddExpenseScreen({ navigation }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [form, setForm] = useState(() => emptyExpense());
  const [errors, setErrors] = useState({});
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));
  const err = (k) => (errors[k] ? t(`money.err.${errors[k]}`) : undefined);
  const save = useMutation({
    mutationFn: createExpense,
    onSuccess: () => {
      qc.invalidateQueries({ predicate: (x) => ['expenses', 'summary'].includes(x.queryKey[0]) });
      navigation.goBack();
    },
  });

  function submit() {
    const r = expenseToBody(form);
    setErrors(r.errors ?? {});
    if (r.body) save.mutate(r.body);
  }

  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>{t('money.addExpense')}</Text>
      <Choice label={t('money.category')} options={CATEGORIES} value={form.category} onChange={set('category')} labelFor={(c) => t(`categories.${c}`)} />
      <Field label={t('money.amount')} value={form.amountInr} onChangeText={set('amountInr')} hint={err('amountInr')} keyboardType="decimal-pad" />
      <Field label={t('money.date')} value={form.spentOn} onChangeText={set('spentOn')} hint={err('spentOn')} autoCapitalize="none" keyboardType="numbers-and-punctuation" />
      <Field label={t('money.note')} value={form.note} onChangeText={set('note')} hint={err('note')} maxLength={200} />
      <ErrorBanner error={save.error} />
      <Button label={t('confirm.save')} onPress={submit} disabled={save.isPending} />
    </Screen>
  );
}
