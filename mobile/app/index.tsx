import { StatusBar } from 'expo-status-bar';
import { StyleSheet, Text, View } from 'react-native';
import { color, headingFamily } from '@shared/tokens';

export default function Index() {
  return (
    <View style={styles.root}>
      <Text style={styles.wordmark}>CropCare</Text>
      <StatusBar style="dark" />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: color.ground },
  wordmark: { fontFamily: headingFamily('en', 700), fontSize: 44, color: color.accent },
});
