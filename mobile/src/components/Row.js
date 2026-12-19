import { StyleSheet, Text, View } from 'react-native';
import { Button } from './Button';
import { colors, space } from '../theme';

// One saved entry: title, amount, a detail line and a delete button.
export function Row({ title, amount, detail, deleteLabel, onDelete, busy }) {
  return (
    <View style={styles.row}>
      <View style={styles.top}>
        <Text style={styles.title}>{title}</Text>
        <Text style={styles.amount}>{amount}</Text>
      </View>
      <Text style={styles.detail}>{detail}</Text>
      <Button variant="secondary" label={deleteLabel} onPress={onDelete} disabled={busy} />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { backgroundColor: colors.surface, borderRadius: 12, padding: space.m, gap: space.s },
  top: { flexDirection: 'row', justifyContent: 'space-between', gap: space.s },
  title: { fontSize: 19, fontWeight: '700', color: colors.text, flexShrink: 1 },
  amount: { fontSize: 19, fontWeight: '700', color: colors.primary },
  detail: { fontSize: 16, color: colors.muted },
});
