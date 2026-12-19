import { useState } from 'react';
import { Text } from 'react-native';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { confirmCapture, createEarning, rejectCapture } from '../api/captures';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';
import { draftToForm, formToBody, PERIODS, PLATFORMS } from '../utils/earningForm';

export function ConfirmScreen({ route, navigation }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { captureId, draft, aiFailed } = route.params;
  const [form, setForm] = useState(() => draftToForm(draft));
  const [errors, setErrors] = useState({});
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));
  const review = new Set(draft?.needsReview ?? []);
  const err = (k) => (errors[k] ? t(`confirm.err.${errors[k]}`) : undefined);
  const hint = (k) => (review.has(k) ? t('confirm.check') : undefined);

  const done = () => {
    qc.invalidateQueries({ queryKey: ['summary'] });
    navigation.popToTop();
  };
  const save = useMutation({
    mutationFn: (body) => (captureId ? confirmCapture(captureId, body) : createEarning(body)),
    onSuccess: done,
  });
  const reject = useMutation({ mutationFn: () => rejectCapture(captureId), onSuccess: done });

  function submit() {
    const r = formToBody(form);
    setErrors(r.errors ?? {});
    if (r.body) save.mutate(r.body);
  }

  return (
    <Screen>
      <Text accessibilityRole="header" style={{ fontSize: 28, fontWeight: '700', color: colors.primary }}>
        {t('confirm.title')}
      </Text>
      {aiFailed ? <Text style={{ fontSize: 18, color: colors.text }}>{t('confirm.aiFailed')}</Text> : null}
      {draft ? <Text style={{ fontSize: 18, color: colors.text }}>{t('confirm.intro')}</Text> : null}

      <Choice label={t('confirm.platform')} options={PLATFORMS} value={form.platform} onChange={set('platform')} labelFor={(p) => t(`platforms.${p}`)} error={err('platform')} />
      <Choice label={t('confirm.period')} options={PERIODS} value={form.periodType} onChange={set('periodType')} labelFor={(p) => t(`periods.${p}`)} />
      <Field label={t('confirm.dateFrom')} value={form.dateFrom} onChangeText={set('dateFrom')} hint={err('dateFrom') ?? hint('dateFrom')} autoCapitalize="none" keyboardType="numbers-and-punctuation" />
      <Field label={t('confirm.dateTo')} value={form.dateTo} onChangeText={set('dateTo')} hint={err('dateTo') ?? hint('dateTo')} autoCapitalize="none" keyboardType="numbers-and-punctuation" />
      <Field label={t('confirm.amount')} value={form.amountInr} onChangeText={set('amountInr')} hint={err('amountInr') ?? hint('amountInr')} keyboardType="decimal-pad" />
      <Field label={t('confirm.trips')} value={form.trips} onChangeText={set('trips')} hint={err('trips') ?? hint('trips')} keyboardType="number-pad" />
      <Field label={t('confirm.hours')} value={form.onlineHours} onChangeText={set('onlineHours')} hint={err('onlineHours') ?? hint('onlineHours')} keyboardType="decimal-pad" />
      <Field label={t('confirm.incentives')} value={form.incentivesInr} onChangeText={set('incentivesInr')} hint={err('incentivesInr') ?? hint('incentivesInr')} keyboardType="decimal-pad" />

      <ErrorBanner error={save.error ?? reject.error} />
      <Button label={t('confirm.save')} onPress={submit} disabled={save.isPending || reject.isPending} />
      {captureId ? (
        <Button variant="secondary" label={t('confirm.reject')} onPress={() => reject.mutate()} disabled={save.isPending || reject.isPending} />
      ) : null}
    </Screen>
  );
}
