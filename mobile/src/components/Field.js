import { StyleSheet, Text, TextInput, View } from 'react-native';
import { colors, MIN_TOUCH } from '../theme';

export function Field({ label, hint, ...input }) {
  return (
    <View style={styles.wrap}>
      <Text style={styles.label}>{label}</Text>
      <TextInput accessibilityLabel={label} placeholderTextColor={colors.muted} style={styles.input} {...input} />
      {hint ? <Text style={styles.hint}>{hint}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  label: { fontSize: 18, fontWeight: '600', color: colors.text },
  input: { minHeight: MIN_TOUCH + 8, borderWidth: 2, borderColor: colors.border, borderRadius: 12, paddingHorizontal: 14, fontSize: 20, color: colors.text },
  hint: { fontSize: 16, color: colors.muted },
});
