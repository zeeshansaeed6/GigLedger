import { useState } from 'react';
import { ActivityIndicator, Share, StyleSheet, Text, TextInput } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { addEvidence, createIncident, draftAppeal, updateIncident } from '../api/incidents';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { colors } from '../theme';
import { PLATFORMS } from '../utils/earningForm';
import { emptyIncident, INCIDENT_TYPES, incidentToBody, shareText } from '../utils/incidentForm';

// Steps: details -> evidence -> statement -> draft. An existing incident resumes at evidence or draft.
export function IncidentWizardScreen({ route, navigation }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const existing = route.params?.incident ?? null;
  const [incident, setIncident] = useState(existing);
  const [step, setStep] = useState(existing ? (existing.appealDraft ? 'draft' : 'evidence') : 'details');
  const [form, setForm] = useState(() => emptyIncident());
  const [errors, setErrors] = useState({});
  const [statement, setStatement] = useState('');
  const [subject, setSubject] = useState('');
  const [letter, setLetter] = useState(existing?.appealDraft ?? '');
  const [placeholders, setPlaceholders] = useState([]);
  const [notice, setNotice] = useState(null);
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));
  const err = (k) => (errors[k] ? t(`incidents.err.${errors[k]}`) : undefined);
  const refresh = () => qc.invalidateQueries({ queryKey: ['incidents'] });

  const create = useMutation({
    mutationFn: createIncident,
    onSuccess: (i) => {
      setIncident(i);
      setStep('evidence');
      refresh();
    },
  });
  const evidence = useMutation({ mutationFn: (file) => addEvidence(incident.id, file), onSuccess: (i) => { setIncident(i); refresh(); } });
  const draft = useMutation({
    mutationFn: () => draftAppeal(incident.id, statement.trim()),
    onSuccess: (d) => {
      setSubject(d.subject);
      setLetter(d.body);
      setPlaceholders(d.placeholders ?? []);
      setNotice(d.disclaimer);
      setStep('draft');
      refresh();
    },
  });
  const save = useMutation({
    mutationFn: (patch) => updateIncident(incident.id, patch),
    onSuccess: (i, patch) => {
      setIncident(i);
      refresh();
      if (patch.status) navigation.goBack();
    },
  });

  async function pickEvidence() {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.8 });
    if (!r.canceled) evidence.mutate({ uri: r.assets[0].uri, mimeType: r.assets[0].mimeType });
  }
  function next() {
    const r = incidentToBody(form);
    setErrors(r.errors ?? {});
    if (r.body) create.mutate(r.body);
  }

  const failure = create.error ?? evidence.error ?? draft.error ?? save.error;
  return (
    <Screen>
      <Text accessibilityRole="header" style={styles.title}>{t(`incidents.step.${step}`)}</Text>
      <ErrorBanner error={failure} />

      {step === 'details' ? (
        <>
          <Choice label={t('incidents.platform')} options={PLATFORMS} value={form.platform} onChange={set('platform')} labelFor={(p) => t(`platforms.${p}`)} error={err('platform')} />
          <Choice label={t('incidents.what')} options={INCIDENT_TYPES} value={form.type} onChange={set('type')} labelFor={(x) => t(`incidents.type.${x}`)} />
          <Field label={t('incidents.date')} value={form.occurredOn} onChangeText={set('occurredOn')} hint={err('occurredOn')} autoCapitalize="none" keyboardType="numbers-and-punctuation" />
          <Field label={t('incidents.reason')} value={form.reasonStated} onChangeText={set('reasonStated')} hint={err('reasonStated') ?? t('incidents.reasonHint')} multiline maxLength={1000} />
          <Button label={t('common.continue')} onPress={next} disabled={create.isPending} />
        </>
      ) : null}

      {step === 'evidence' ? (
        <>
          <Text style={styles.body}>{t('incidents.evidenceBody')}</Text>
          <Text style={styles.muted}>{t('incidents.evidenceCount', { count: incident.evidenceUrls.length })}</Text>
          {evidence.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
          <Button variant="secondary" label={t('incidents.addEvidence')} onPress={pickEvidence} disabled={evidence.isPending} />
          <Button label={t('common.continue')} onPress={() => setStep('statement')} />
        </>
      ) : null}

      {step === 'statement' ? (
        <>
          <Text style={styles.body}>{t('incidents.statementBody')}</Text>
          <Field label={t('incidents.statement')} value={statement} onChangeText={setStatement} multiline maxLength={4000} />
          {draft.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('incidents.writing')} /> : null}
          <Button label={t('incidents.makeLetter')} onPress={() => draft.mutate()} disabled={draft.isPending} />
          <Button variant="secondary" label={t('incidents.writeMyself')} onPress={() => setStep('draft')} disabled={draft.isPending} />
        </>
      ) : null}

      {step === 'draft' ? (
        <>
          {notice ? <Text style={styles.muted}>{notice}</Text> : <Text style={styles.muted}>{t('incidents.disclaimer')}</Text>}
          {placeholders.length ? <Text style={styles.warn}>{t('incidents.fillIn', { items: placeholders.join(', ') })}</Text> : null}
          {subject ? <Text style={styles.subject}>{subject}</Text> : null}
          <TextInput
            accessibilityLabel={t('incidents.letter')}
            style={styles.letter}
            value={letter}
            onChangeText={setLetter}
            multiline
            textAlignVertical="top"
            maxLength={8000}
          />
          <Button label={t('incidents.saveLetter')} onPress={() => save.mutate({ appealDraft: letter })} disabled={save.isPending || !letter.trim()} />
          <Button variant="secondary" label={t('incidents.share')} onPress={() => Share.share({ message: shareText(subject, letter) })} disabled={!letter.trim()} />
          <Button variant="secondary" label={t('incidents.markSent')} onPress={() => save.mutate({ appealDraft: letter, status: 'appealed' })} disabled={save.isPending || !letter.trim()} />
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  title: { fontSize: 28, fontWeight: '700', color: colors.primary },
  body: { fontSize: 19, color: colors.text },
  muted: { fontSize: 16, color: colors.muted },
  warn: { fontSize: 17, color: colors.danger, fontWeight: '600' },
  subject: { fontSize: 18, fontWeight: '700', color: colors.text },
  letter: { minHeight: 260, borderWidth: 2, borderColor: colors.border, borderRadius: 12, padding: 14, fontSize: 18, color: colors.text },
});
