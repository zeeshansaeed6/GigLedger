import { Pressable, StyleSheet, Text, View } from 'react-native';
import { colors, MIN_TOUCH } from '../theme';

// A row of big tappable options (one selected).
export function Choice({ label, options, value, onChange, labelFor = (o) => o, error }) {
  return (
    <View style={styles.wrap}>
      <Text style={styles.label}>{label}</Text>
      <View style={styles.row}>
        {options.map((o) => {
          const on = o === value;
          return (
            <Pressable
              key={o}
              accessibilityRole="radio"
              accessibilityState={{ selected: on }}
              accessibilityLabel={labelFor(o)}
              onPress={() => onChange(o)}
              style={[styles.chip, on && styles.on]}
            >
              <Text style={[styles.text, on && styles.onText]}>{labelFor(o)}</Text>
            </Pressable>
          );
        })}
      </View>
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  label: { fontSize: 18, fontWeight: '600', color: colors.text },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { minHeight: MIN_TOUCH, paddingHorizontal: 16, justifyContent: 'center', borderRadius: 24, borderWidth: 2, borderColor: colors.border },
  on: { backgroundColor: colors.primary, borderColor: colors.primary },
  text: { fontSize: 17, color: colors.text },
  onText: { color: '#fff', fontWeight: '600' },
  error: { fontSize: 16, color: colors.danger },
});
