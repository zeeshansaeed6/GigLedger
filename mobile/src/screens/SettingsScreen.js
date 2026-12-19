import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, StyleSheet, Switch, Text, View } from 'react-native';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { deleteMe, getMe, updateMe } from '../api/me';
import { useAuth } from '../auth/AuthContext';
import { Button } from '../components/Button';
import { Choice } from '../components/Choice';
import { ErrorBanner } from '../components/ErrorBanner';
import { Field } from '../components/Field';
import { Screen } from '../components/Screen';
import { LANGUAGES } from '../i18n';
import { saveLanguage } from '../storage/tokens';
import { colors, space } from '../theme';
import { profileToForm, profileToPatch } from '../utils/profileForm';

export function SettingsScreen() {
  const { t, i18n } = useTranslation();
  const qc = useQueryClient();
  const { signOut } = useAuth();
  const me = useQuery({ queryKey: ['me'], queryFn: getMe });
  const [form, setForm] = useState(profileToForm(null));
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (me.data) setForm(profileToForm(me.data));
  }, [me.data]);

  const patch = useMutation({
    mutationFn: updateMe,
    onSuccess: (next) => qc.setQueryData(['me'], next),
  });
  const remove = useMutation({ mutationFn: deleteMe, onSuccess: signOut });

  const setLanguage = async (lng) => {
    await i18n.changeLanguage(lng);
    await saveLanguage(lng);
    patch.mutate({ language: lng });
  };
  const setPool = (on) => {
    if (!on) return patch.mutate({ poolOptIn: false });
    Alert.alert(t('settings.poolTitle'), t('settings.poolConfirm'), [
      { text: t('common.back'), style: 'cancel' },
      { text: t('settings.poolYes'), onPress: () => patch.mutate({ poolOptIn: true }) },
    ]);
  };
  const confirmDelete = () =>
    Alert.alert(t('settings.deleteTitle'), t('settings.deleteBody'), [
      { text: t('common.back'), style: 'cancel' },
      { text: t('settings.deleteYes'), style: 'destructive', onPress: () => remove.mutate() },
    ]);
  const saveProfile = () => patch.mutate(profileToPatch(form), { onSuccess: () => setSaved(true) });
  const edit = (k) => (v) => {
    setSaved(false);
    setForm((f) => ({ ...f, [k]: v }));
  };

  return (
    <Screen>
      <Text accessibilityRole="header" style={styles.title}>{t('settings.title')}</Text>
      {me.isPending ? <ActivityIndicator color={colors.primary} accessibilityLabel={t('common.loading')} /> : null}
      <ErrorBanner error={me.error ?? patch.error ?? remove.error} />
      {me.isError ? <Button variant="secondary" label={t('common.retry')} onPress={() => me.refetch()} /> : null}
      {me.data ? (
        <>
          <Choice label={t('settings.language')} options={LANGUAGES} value={me.data.language} onChange={setLanguage} labelFor={(l) => t(`language.${l}`)} />

          <Field label={t('settings.name')} value={form.name} onChangeText={edit('name')} maxLength={80} />
          <Field label={t('settings.city')} value={form.city} onChangeText={edit('city')} maxLength={80} />
          <Field label={t('settings.area')} value={form.areaCode} onChangeText={edit('areaCode')} maxLength={40} hint={t('settings.areaHint')} />
          <Button label={t('confirm.save')} onPress={saveProfile} disabled={patch.isPending} />
          {saved ? <Text accessibilityRole="alert" style={styles.ok}>{t('settings.saved')}</Text> : null}

          <View style={styles.card}>
            <View style={styles.switchRow}>
              <Text style={styles.cardTitle}>{t('settings.poolTitle')}</Text>
              <Switch
                accessibilityLabel={t('settings.poolTitle')}
                value={me.data.poolOptIn}
                onValueChange={setPool}
                disabled={patch.isPending}
                trackColor={{ true: colors.primary }}
              />
            </View>
            <Text style={styles.body}>{t('settings.poolBody')}</Text>
          </View>

          <Button variant="secondary" label={t('home.logout')} onPress={signOut} />
          <Button variant="secondary" label={t('settings.deleteTitle')} onPress={confirmDelete} disabled={remove.isPending} />
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  title: { fontSize: 28, fontWeight: '700', color: colors.primary },
  card: { backgroundColor: colors.surface, borderRadius: 12, padding: space.m, gap: space.s },
  switchRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: space.m },
  cardTitle: { fontSize: 19, fontWeight: '700', color: colors.text, flexShrink: 1 },
  body: { fontSize: 17, color: colors.text },
  ok: { fontSize: 17, color: colors.primary, fontWeight: '600' },
});
